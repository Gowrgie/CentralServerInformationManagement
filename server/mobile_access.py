"""Door-aware access requests from the mobile app (CSIM-8).

The mobile app signs in once through CSIM-9's session service and then
requests access to a specific door per request. This reports results with
the same vocabulary every other access method (buttons, GUI, facial
recognition on a node) uses, so the app's status handling doesn't need a
special case for itself.

Depends on CSIM-9 (server/sessions.py) for session validation -- merge
CSIM-9 before this one, or at least before running this module's tests.
"""
import logging
from datetime import datetime, timezone
from uuid import uuid4

from . import DOOR_CODES
from .database import open_database
from .sessions import resolve_session

# Same four-value vocabulary CSIM-11 established for every access method.
AUTHORIZED = "authorized"
NO_PERMISSION = "no permission"
NOT_RECOGNIZED = "not recognized"
SYSTEM_ERROR = "system error"


class InvalidRequest(ValueError):
    """The request is missing a required field or names an invalid door."""


def request_mobile_access(payload):
    """Decide and record a door-specific access request from the app.

    payload: {"sessionToken": str, "door": "EXTERIOR" | "INTERIOR"}

    Returns {"door": str, "result": str}, where result is one of
    AUTHORIZED, NO_PERMISSION, NOT_RECOGNIZED or SYSTEM_ERROR.
    """
    door = payload.get("door")
    if door not in DOOR_CODES:
        raise InvalidRequest("door must be EXTERIOR or INTERIOR.")

    token = payload.get("sessionToken")
    if not isinstance(token, str) or not token.strip():
        raise InvalidRequest("sessionToken is required.")

    try:
        user = resolve_session(token)
        result = _decide(user, door)
        _record_attempt(user, door, result)
    except Exception:
        logging.getLogger(__name__).exception("Could not process mobile access request")
        return {"door": door, "result": SYSTEM_ERROR}

    return {"door": door, "result": result}


def _decide(user, door):
    if user is None:
        return NOT_RECOGNIZED
    if door in user["permissions"]:
        return AUTHORIZED
    return NO_PERMISSION


def _record_attempt(user, door, result):
    with open_database() as database, database.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO access_attempts
                (event_id, user_id, door_id, occurred_at, access_method, result)
            SELECT %s, %s, door_id, %s, %s, %s FROM doors WHERE code = %s
            """,
            (
                str(uuid4()),
                user["id"] if user else None,
                datetime.now(timezone.utc).replace(tzinfo=None),
                "mobile",
                result,
                door,
            ),
        )
