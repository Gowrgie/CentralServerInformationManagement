"""HTTP API del servidor central -- contrato de API v1 (Equipo 2 <-> Equipo 3),
más lo que pidió Equipo 4 para su rúbrica (contrato_integracion_propuesto.md).

Rutas versionadas, autenticación por token de nodo, y 503 en vez de un
"system error" ambiguo cuando falla la base de datos.

Para correr con TLS (un certificado autofirmado es suficiente para el
laboratorio/demo -- el contrato permite token + TLS en vez de mTLS completo
si no da tiempo de emitir certificados de cliente para cada nodo):

    uvicorn server.api:app --host 0.0.0.0 --port 8443 \\
        --ssl-keyfile certs/server.key --ssl-certfile certs/server.crt
"""
import logging
from typing import Optional

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from . import DOOR_CODES
from .contract import ACCESS_METHODS, PHYSICAL_RESULTS, SYNCED_RESULTS
from .events import synchronize_events
from .mobile_access import InvalidRequest as InvalidMobileRequest
from .mobile_access import SessionInvalid, get_mobile_access_status, request_mobile_access
from .node_auth import NodeAuthError, authenticate_node
from .node_commands import COMMANDS, update_attempt_result
from .node_requests import InvalidRequest as InvalidNodeRequest
from .node_requests import receive_node_request
from .presence import is_present
from .presence import report as report_presence
from .sessions import SignInError, end_session, sign_in

app = FastAPI(title="Central Server - Access API (contrato v1)")
logger = logging.getLogger(__name__)

# Tope del long-poll de /api/v1/nodes/{nodeId}/commands -- evita que un nodo
# (o un cliente malicioso) deje una conexión HTTP abierta indefinidamente.
MAX_COMMAND_WAIT_SECONDS = 25


class AccessRequest(BaseModel):
    requestId: str
    nodeId: str
    door: str
    identifier: Optional[str] = None
    accessMethod: str


class LoginRequest(BaseModel):
    identifier: str


class LogoutRequest(BaseModel):
    sessionToken: str


class MobileAccessRequest(BaseModel):
    sessionToken: str
    door: str
    requestId: str


class PresenceReport(BaseModel):
    door: str
    present: bool


class CommandAck(BaseModel):
    outcome: str


# --------------------------------------------------------------------- #
# Rutas del contrato (Equipo 1 / Equipo 2 -- nodos de puerta)
# --------------------------------------------------------------------- #

@app.get("/api/v1/health")
def health():
    return {"status": "ok"}


@app.post("/api/v1/access-requests")
def access_requests(
    request: AccessRequest,
    authorization: str = Header(None),
    x_node_id: str = Header(None, alias="X-Node-Id"),
):
    try:
        node = authenticate_node(
            authorization, x_node_id, door=request.door, payload_node_id=request.nodeId
        )
    except NodeAuthError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error

    try:
        return receive_node_request(request.model_dump(), node)
    except InvalidNodeRequest as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:  # falla de base de datos u otra cosa interna
        logger.exception("No se pudo procesar requestId=%s", request.requestId)
        raise HTTPException(
            status_code=503,
            detail="El servidor no pudo procesar la solicitud; reintentar.",
        ) from error


@app.post("/api/v1/events/sync")
def events_sync(
    payload: dict,
    authorization: str = Header(None),
    x_node_id: str = Header(None, alias="X-Node-Id"),
):
    try:
        node = authenticate_node(authorization, x_node_id)
    except NodeAuthError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error

    events = payload.get("events")
    if not isinstance(events, list):
        raise HTTPException(status_code=400, detail="events debe ser una lista.")

    for event in events:
        result = event.get("result")
        if result not in SYNCED_RESULTS:
            raise HTTPException(
                status_code=400,
                detail=f"result inválido: {result!r}. Debe ser uno de {SYNCED_RESULTS}.",
            )
        access_method = event.get("accessMethod")
        if access_method not in ACCESS_METHODS:
            raise HTTPException(
                status_code=400,
                detail=f"accessMethod inválido: {access_method!r}. Debe ser uno de {ACCESS_METHODS}.",
            )

    try:
        return synchronize_events(events)
    except Exception as error:
        logger.exception(
            "No se pudo sincronizar el lote de eventos del nodo %s", node["node_id"]
        )
        raise HTTPException(
            status_code=503,
            detail="El servidor no pudo procesar el lote; reintentar.",
        ) from error


@app.get("/api/v1/nodes/{node_id}/commands")
def get_commands(
    node_id: str,
    wait: int = 20,
    authorization: str = Header(None),
    x_node_id: str = Header(None, alias="X-Node-Id"),
):
    """Long-poll: el nodo pregunta si hay una orden de apertura pendiente.

    Propuesta de Equipo 4 (3.1/2.1) para que la puerta se mueva cuando la app
    autoriza un acceso -- lo que la sección 4 del contrato de Equipo 2 dejaba
    sin resolver. Equipo 2 todavía tiene que implementar el lado que llama a
    esta ruta.
    """
    try:
        node = authenticate_node(authorization, x_node_id)
    except NodeAuthError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    if node["node_id"] != node_id:
        raise HTTPException(status_code=403, detail="node_id de la ruta no coincide con el token.")

    timeout = min(max(wait, 0), MAX_COMMAND_WAIT_SECONDS)
    command = COMMANDS.wait(node_id, timeout=timeout)
    return {"commands": [command] if command else []}


@app.post("/api/v1/nodes/{node_id}/commands/{command_id}/ack")
def ack_command(
    node_id: str,
    command_id: str,
    payload: CommandAck,
    authorization: str = Header(None),
    x_node_id: str = Header(None, alias="X-Node-Id"),
):
    """El nodo confirma cómo terminó una orden de apertura ya entregada."""
    try:
        node = authenticate_node(authorization, x_node_id)
    except NodeAuthError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    if node["node_id"] != node_id:
        raise HTTPException(status_code=403, detail="node_id de la ruta no coincide con el token.")

    if payload.outcome not in PHYSICAL_RESULTS:
        raise HTTPException(
            status_code=400,
            detail=f"outcome inválido: {payload.outcome!r}. Debe ser uno de {PHYSICAL_RESULTS}.",
        )

    command = COMMANDS.ack(node_id, command_id)
    if command is None:
        raise HTTPException(status_code=404, detail="commandId desconocido o ya confirmado.")

    try:
        update_attempt_result(command["requestId"], payload.outcome)
    except Exception as error:
        logger.exception("No se pudo guardar el resultado físico de %s", command_id)
        raise HTTPException(
            status_code=503, detail="No se pudo guardar el resultado; reintentar."
        ) from error
    return {"status": "ok"}


@app.post("/api/v1/nodes/{node_id}/presence")
def receive_presence_report(
    node_id: str,
    payload: PresenceReport,
    authorization: str = Header(None),
    x_node_id: str = Header(None, alias="X-Node-Id"),
):
    """El nodo reporta si su PIR detecta presencia (pedido 3.3/2.3 de Equipo 4)."""
    try:
        node = authenticate_node(authorization, x_node_id, door=payload.door)
    except NodeAuthError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    if node["node_id"] != node_id:
        raise HTTPException(status_code=403, detail="node_id de la ruta no coincide con el token.")

    report_presence(payload.door, payload.present)
    return {"status": "ok"}


# --------------------------------------------------------------------- #
# Rutas de la app móvil (Equipo 4)
# --------------------------------------------------------------------- #

@app.post("/auth/login")
def login(request: LoginRequest):
    try:
        token = sign_in(request.identifier)
    except SignInError as error:
        raise HTTPException(status_code=401, detail=str(error)) from error
    except Exception as error:
        logger.exception("No se pudo iniciar sesión para identifier=%s", request.identifier)
        raise HTTPException(
            status_code=503, detail="El servidor no pudo procesar el login; reintentar."
        ) from error
    return {"sessionToken": token}


@app.post("/auth/logout")
def logout(request: LogoutRequest):
    """end_session() ya existe y es segura de llamar dos veces (pedido 3.5)."""
    end_session(request.sessionToken)
    return {"status": "ok"}


@app.get("/presence")
def presence(door: str):
    """La app consulta si hay presencia antes de dejar pedir acceso (3.3, C3)."""
    if door not in DOOR_CODES:
        raise HTTPException(status_code=422, detail="door debe ser EXTERIOR o INTERIOR.")
    return {"door": door, "present": is_present(door)}


@app.post("/access/mobile")
def access_mobile(request: MobileAccessRequest):
    try:
        return request_mobile_access(request.model_dump())
    except InvalidMobileRequest as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SessionInvalid as error:
        raise HTTPException(status_code=401, detail=str(error)) from error
    except Exception as error:
        logger.exception("No se pudo procesar la solicitud móvil requestId=%s", request.requestId)
        raise HTTPException(
            status_code=503,
            detail="El servidor no pudo procesar la solicitud; reintentar.",
        ) from error


@app.get("/access/mobile/{request_id}")
def access_mobile_status(request_id: str):
    """La app consulta el resultado final (incluyendo el físico) por requestId (3.2)."""
    status = get_mobile_access_status(request_id)
    if status is None:
        raise HTTPException(status_code=404, detail="requestId desconocido.")
    return status
