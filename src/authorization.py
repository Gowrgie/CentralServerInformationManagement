"""Central door authorization for buttons, GUI, facial recognition and mobile."""
import logging
from contextlib import closing
from enum import Enum
from typing import Optional


class Result(str, Enum):
    AUTHORIZED = "authorized"
    NO_PERMISSION = "no permission"
    NOT_RECOGNIZED = "not recognized"
    SYSTEM_ERROR = "system error"


_LOOKUP = """
    SELECT u.user_id, p.user_id
    FROM DOORS AS d
    LEFT JOIN USERS AS u ON u.user_id = %s
    LEFT JOIN DOOR_PERMISSIONS AS p
      ON p.user_id = u.user_id AND p.door_id = d.door_id
    WHERE d.code = %s
"""


def authorize(connection, verified_user_id: Optional[int], door_code: str) -> Result:
    """Check a verified identity against the server-selected door.

    Callers supply a MySQL connection with a tuple cursor and retain ownership.
    Pass None if identity verification failed. Never pass a client-claimed ID.
    """
    if verified_user_id is None:
        return Result.NOT_RECOGNIZED
    try:
        with closing(connection.cursor()) as cursor:
            cursor.execute(_LOOKUP, (verified_user_id, door_code))
            row = cursor.fetchone()
        if row is None:  # Unknown door
            return Result.SYSTEM_ERROR
        user_id, grant_user_id = row
        if user_id is None:
            return Result.NOT_RECOGNIZED
        if grant_user_id is None:
            return Result.NO_PERMISSION
        return Result.AUTHORIZED
    except Exception:
        logging.getLogger(__name__).exception("Central authorization lookup failed")
        return Result.SYSTEM_ERROR
