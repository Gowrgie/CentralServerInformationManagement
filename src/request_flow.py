"""Process live requests on a dedicated, non-autocommit MySQL connection."""
from contextlib import closing
from datetime import datetime, timezone
import logging
from uuid import uuid4

from .authorization import Result, authorize


_INSERT = """
    INSERT INTO ACCESS_ATTEMPTS
        (event_id, user_id, occurred_at, door_id, requested_door_code, access_method, result)
    VALUES
        (%s, (SELECT user_id FROM USERS WHERE user_id = %s), %s,
         (SELECT door_id FROM DOORS WHERE code = %s), %s, %s, %s)
"""


def log_attempt(connection, event_id, user_id, occurred_at, door_code, access_method, result):
    """Append the decision. The request handler owns the transaction."""
    with closing(connection.cursor()) as cursor:
        cursor.execute(_INSERT, (
            event_id, user_id, occurred_at, door_code, door_code, access_method, result.value,
        ))


def process_access_request(connection, verified_user_id, door_code, access_method):
    """Use the trusted node/session identity, door and mechanism for this request.

    Returns the authorization result only after recording it. An unknown door
    retains its supplied code even though it has no matching door identifier.
    """
    occurred_at = datetime.now(timezone.utc).replace(tzinfo=None)
    try:
        result = authorize(connection, verified_user_id, door_code)
        log_attempt(connection, str(uuid4()), verified_user_id, occurred_at,
                    door_code, access_method, result)
        connection.commit()
        return result
    except Exception:
        logger = logging.getLogger(__name__)
        logger.exception("Could not persist access decision")
        try:
            connection.rollback()
        except Exception:
            logger.exception("Could not roll back access request")
        return Result.SYSTEM_ERROR
