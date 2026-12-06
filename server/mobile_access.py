"""Door-aware access requests from the mobile app (CSIM-8).

Revisado contra la propuesta de Equipo 4 (contrato_integracion_propuesto.md,
puntos 3.2 y 3.4):

1. Ahora acepta un `requestId` de la app y lo guarda como `event_id` -- igual
   que node_requests.py -- para que un reintento de la app no duplique la
   fila y para que la app pueda consultar el estado con ese mismo id.
2. Una sesión inválida o vencida levanta SessionInvalid (el caller responde
   401), en vez de reportarse como el resultado de negocio "not recognized"
   con 200 -- la app necesita distinguir "vuelve a hacer login" de "este
   usuario no tiene permiso".
3. Cuando el resultado es AUTHORIZED, encola una orden para el nodo de esa
   puerta (server/node_commands.py) en vez de asumir que la puerta se abre
   sola -- el resultado físico (door opened / interlock blocked / ...) llega
   después, vía el ack del nodo, y se consulta con get_mobile_access_status().
4. Una falla de base de datos ya NO se convierte en "system error" con 200 --
   se deja propagar para que la API responda 503, igual que en node_requests.py.

Depende de CSIM-9 (server/sessions.py) para validar la sesión -- mergear
CSIM-9 antes que este, o al menos antes de correr las pruebas de este módulo.
"""
import logging

from datetime import datetime, timezone

import mysql.connector
from mysql.connector import errorcode

from . import DOOR_CODES
from .contract import LIVE_RESULTS
from .database import open_database
from .node_commands import COMMANDS, node_for_door
from .sessions import resolve_session

# Mismo vocabulario de cuatro valores que CSIM-11 estableció -- aquí solo la
# DECISIÓN del servidor, nunca el resultado físico (ver node_commands.py).
AUTHORIZED, NO_PERMISSION, NOT_RECOGNIZED, SYSTEM_ERROR = LIVE_RESULTS


class InvalidRequest(ValueError):
    """The request is missing a required field or names an invalid door."""


class SessionInvalid(ValueError):
    """sessionToken is missing, unknown, or expired -- caller should answer 401."""


def request_mobile_access(payload):
    """Decide and record a door-specific access request from the app.

    payload: {"sessionToken": str, "door": "EXTERIOR" | "INTERIOR", "requestId": str}

    Returns {"requestId": str, "door": str, "result": str}. `result` es solo
    la DECISIÓN del servidor (AUTHORIZED, NO_PERMISSION) -- no el resultado
    físico. Cuando es AUTHORIZED, ya se encoló una orden para el nodo de esa
    puerta; usa get_mobile_access_status(requestId) para ver si ya abrió.

    Raises InvalidRequest para una petición mal formada (caller -> 400).
    Raises SessionInvalid si la sesión no existe o venció (caller -> 401).
    Deja propagar una falla de base de datos sin atraparla (caller -> 503).
    """
    door = payload.get("door")
    if door not in DOOR_CODES:
        raise InvalidRequest("door must be EXTERIOR or INTERIOR.")

    request_id = payload.get("requestId")
    if not isinstance(request_id, str) or not request_id.strip():
        raise InvalidRequest("requestId is required.")

    token = payload.get("sessionToken")
    if not isinstance(token, str) or not token.strip():
        raise InvalidRequest("sessionToken is required.")

    user = resolve_session(token)
    if user is None:
        raise SessionInvalid("Session is missing, unknown, or expired.")

    result = _decide(user, door)
    _record_attempt(request_id, user, door, result)

    if result == AUTHORIZED:
        node_id = node_for_door(door)
        if node_id is not None:
            COMMANDS.enqueue(
                node_id,
                door=door,
                request_id=request_id,
                identifier=user["identifier"],
                user_id=user["id"],
            )
        else:
            logging.getLogger(__name__).error(
                "No hay un nodo activo dado de alta para la puerta %s -- no se puede abrir.",
                door,
            )

    return {"requestId": request_id, "door": door, "result": result}


def get_mobile_access_status(request_id):
    """Regresa el resultado guardado para un requestId, o None si no existe.

    Empieza como la decisión del servidor (AUTHORIZED/NO_PERMISSION) y se
    convierte en el resultado físico del nodo (door opened/interlock
    blocked/...) en cuanto este confirma la orden con su ack.
    """
    with open_database() as database, database.cursor(dictionary=True) as cursor:
        cursor.execute(
            """
            SELECT doors.code AS door, access_attempts.result AS result
            FROM access_attempts JOIN doors ON doors.door_id = access_attempts.door_id
            WHERE access_attempts.event_id = %s
            """,
            (request_id,),
        )
        row = cursor.fetchone()
    if row is None:
        return None
    return {"requestId": request_id, "door": row["door"], "result": row["result"]}


def _decide(user, door):
    # resolve_session() ya filtra usuarios inactivos (regresa None), así que
    # aquí siempre llega un usuario activo -- solo falta el permiso.
    if door in user["permissions"]:
        return AUTHORIZED
    return NO_PERMISSION


def _record_attempt(request_id, user, door, result):
    with open_database() as database, database.cursor() as cursor:
        try:
            cursor.execute(
                """
                INSERT INTO access_attempts
                    (event_id, user_id, door_id, occurred_at, access_method, result)
                SELECT %s, %s, door_id, %s, %s, %s FROM doors WHERE code = %s
                """,
                (
                    request_id,
                    user["id"],
                    datetime.now(timezone.utc).replace(tzinfo=None),
                    "mobile",
                    result,
                    door,
                ),
            )
            return
        except mysql.connector.Error as error:
            if error.errno != errorcode.ER_DUP_ENTRY:
                raise

        cursor.execute(
            "SELECT user_id, access_method, result FROM access_attempts WHERE event_id = %s",
            (request_id,),
        )
        existing = cursor.fetchone()
        same_request = (
            existing is not None
            and existing[0] == user["id"]
            and existing[1] == "mobile"
            and existing[2] == result
        )
        if not same_request:
            raise InvalidRequest(
                f"requestId {request_id!r} was already used for a different request."
            )
        # Mismo evento reintentado por la app -- la fila ya existe, nada más que hacer.
