"""Receive and identify live access requests from either door node (CSIM-10).

Both the exterior and interior nodes submit the same request shape. The
"door" field is the only thing that tells the server which door a given
request is for, so one function serves both nodes -- there is no separate
code path per door.

Depends only on modules already in `server/` (database, users, DOOR_CODES).
No new database grants are needed: the application account already has
SELECT on doors/users/door_permissions and SELECT+INSERT on access_attempts.
"""
import logging
from datetime import datetime, timezone
from uuid import uuid4

from . import DOOR_CODES
from .database import open_database
from .users import find_user_by_identifier

# Same four-value vocabulary CSIM-11 established for every access method.
AUTHORIZED = "authorized"
NO_PERMISSION = "no permission"
NOT_RECOGNIZED = "not recognized"
SYSTEM_ERROR = "system error"


class InvalidRequest(ValueError):
    """The request is missing a required field or names an invalid door."""


def receive_node_request(payload):
    """Decide and record a request coming from a door node.

    payload: {
        "door": "EXTERIOR" | "INTERIOR",
        "identifier": str or None,   # identity captured by the node (e.g. a biometric match)
        "accessMethod": str,         # "buttons", "GUI", "facial", etc.
    }

    Returns {"door": str, "result": str}, where result is one of
    AUTHORIZED, NO_PERMISSION, NOT_RECOGNIZED or SYSTEM_ERROR -- the same
    vocabulary every access method (nodes and the mobile app) reports.
    """
    door = payload.get("door")
    if door not in DOOR_CODES:
        raise InvalidRequest("door must be EXTERIOR or INTERIOR.")

    access_method = payload.get("accessMethod")
    if not isinstance(access_method, str) or not access_method.strip():
        raise InvalidRequest("accessMethod is required.")

    identifier = payload.get("identifier")

    try:
        with open_database() as database:
            user = (
                find_user_by_identifier(database, identifier)
                if isinstance(identifier, str) and identifier.strip()
                else None
            )
            result = _decide(user, door)
            _record_attempt(database, user, door, access_method, result)
    except Exception:
        logging.getLogger(__name__).exception("Could not process node access request")
        return {"door": door, "result": SYSTEM_ERROR}

    return {"door": door, "result": result}


def _decide(user, door):
    if user is None:
        return NOT_RECOGNIZED
    if not user["is_active"]:
        return NO_PERMISSION
    if door in user["permissions"]:
        return AUTHORIZED
    return NO_PERMISSION


def _record_attempt(database, user, door, access_method, result):
    with database.cursor() as cursor:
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
                access_method,
                result,
                door,
            ),
        )
