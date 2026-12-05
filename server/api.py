"""HTTP API del servidor central -- contrato de API v1 (Equipo 2 <-> Equipo 3).

Rutas versionadas, autenticación por token de nodo, y 503 en vez de un
"system error" ambiguo cuando falla la base de datos. Las rutas de la app
móvil (Equipo 4) se dejan igual que antes -- ese contrato no cambió.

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

from .contract import ACCESS_METHODS, SYNCED_RESULTS
from .events import synchronize_events
from .mobile_access import InvalidRequest as InvalidMobileRequest
from .mobile_access import request_mobile_access
from .node_auth import NodeAuthError, authenticate_node
from .node_requests import InvalidRequest as InvalidNodeRequest
from .node_requests import receive_node_request
from .sessions import SignInError, sign_in

app = FastAPI(title="Central Server - Access API (contrato v1)")
logger = logging.getLogger(__name__)


class AccessRequest(BaseModel):
    requestId: str
    nodeId: str
    door: str
    identifier: Optional[str] = None
    accessMethod: str


class LoginRequest(BaseModel):
    identifier: str


class MobileAccessRequest(BaseModel):
    sessionToken: str
    door: str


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


# --------------------------------------------------------------------- #
# Rutas de la app móvil (Equipo 4) -- sin cambios, fuera de este contrato
# --------------------------------------------------------------------- #

@app.post("/auth/login")
def login(request: LoginRequest):
    try:
        token = sign_in(request.identifier)
    except SignInError as error:
        raise HTTPException(status_code=401, detail=str(error)) from error
    return {"sessionToken": token}


@app.post("/access/mobile")
def access_mobile(request: MobileAccessRequest):
    try:
        return request_mobile_access(request.model_dump())
    except InvalidMobileRequest as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
