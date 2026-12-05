"""Receive and decide live access requests from an authenticated door node
(contrato de API, Equipo 2 <-> Equipo 3).

This replaces the CSIM-10 version. Two things changed versus that version:

1. The node now sends its own `requestId`, which becomes the stored event's
   `event_id` -- exactly like events.synchronize_events() already does for
   buffered events. That means a node that retries a live request (e.g.
   because the response was slow or lost) does NOT create a duplicate
   access_attempts row; the second attempt is recognized as the same event.
2. A database failure is NOT caught and turned into result: "system error"
   anymore. It propagates to the caller (server/api.py), which answers with
   HTTP 503 -- a status the node already treats as "offline" and falls back
   to its own local/cached decision for, instead of a final, non-retryable
   "system error".

Depends only on modules already in `server/` (database, users, DOOR_CODES)
plus the new node_auth module for the caller's identity.
"""
from datetime import datetime, timezone

import mysql.connector
from mysql.connector import errorcode

from . import DOOR_CODES
from .contract import ACCESS_METHODS, LIVE_RESULTS
from .database import open_database
from .users import find_user_by_identifier

# Same four-value vocabulary CSIM-11 established for every access method.
# (The contract's extra outcome values -- "door opened", "interlock
# blocked", "opening failed", "no presence" -- are physical outcomes the
# node records locally and reports later through /api/v1/events/sync; the
# server never produces them itself, since it only decides, it doesn't
# touch the door.)
AUTHORIZED, NO_PERMISSION, NOT_RECOGNIZED, SYSTEM_ERROR = LIVE_RESULTS


class InvalidRequest(ValueError):
    """The request is missing a required field or names an invalid value."""


def receive_node_request(payload, node):
    """Decide and record a live request from an authenticated door node.

    payload: {
        "requestId": str,            # the node's own idempotency key
        "door": "EXTERIOR" | "INTERIOR",
        "identifier": str or None,   # identity captured by the node
        "accessMethod": str,         # one of ACCESS_METHODS
    }
    node: {"node_id": str, "door": str}, as returned by
        node_auth.authenticate_node(..., door=payload["door"],
        payload_node_id=payload.get("nodeId")) -- the caller must
        authenticate before calling this, so `node["door"]` is already
        confirmed to match `payload["door"]`.

    Returns {"requestId": str, "door": str, "result": str, "userId": str or None}.

    Raises InvalidRequest for a malformed request (caller -> HTTP 400).
    Lets a database error propagate uncaught (caller -> HTTP 503).
    """
    request_id = payload.get("requestId")
    if not isinstance(request_id, str) or not request_id.strip():
        raise InvalidRequest("requestId is required.")

    door = payload.get("door")
    if door not in DOOR_CODES:
        raise InvalidRequest("door must be EXTERIOR or INTERIOR.")

    access_method = payload.get("accessMethod")
    if access_method not in ACCESS_METHODS:
        raise InvalidRequest(f"accessMethod must be one of {ACCESS_METHODS}.")

    identifier = payload.get("identifier")

    with open_database() as database:
        user = (
            find_user_by_identifier(database, identifier)
            if isinstance(identifier, str) and identifier.strip()
            else None
        )
        result = _decide(user, door)
        _record_attempt(
            database, request_id, user, door, node["node_id"], access_method, result
        )

    return {
        "requestId": request_id,
        "door": door,
        "result": result,
        "userId": user["id"] if user else None,
    }


def _decide(user, door):
    if user is None:
        return NOT_RECOGNIZED
    if not user["is_active"]:
        return NO_PERMISSION
    if door in user["permissions"]:
        return AUTHORIZED
    return NO_PERMISSION


def _record_attempt(database, request_id, user, door, node_id, access_method, result):
    """Insert the event, or confirm a retry under the same requestId.

    Mirrors events.synchronize_events()'s own idempotency: inserting with a
    requestId already used hits the event_id primary key. If the stored row
    matches this same request, that's just the node retrying -- nothing
    more to do. If it doesn't match, the node reused a requestId for a
    genuinely different request, which is a bug on the node side worth
    surfacing rather than silently overwriting the original record.
    """
    with database.cursor(dictionary=True) as cursor:
        try:
            cursor.execute(
                """
                INSERT INTO access_attempts
                    (event_id, user_id, door_id, node_id, occurred_at, access_method, result)
                SELECT %s, %s, door_id, %s, %s, %s, %s FROM doors WHERE code = %s
                """,
                (
                    request_id,
                    user["id"] if user else None,
                    node_id,
                    datetime.now(timezone.utc).replace(tzinfo=None),
                    access_method,
                    result,
                    door,
                ),
            )
            return
        except mysql.connector.Error as error:
            if error.errno != errorcode.ER_DUP_ENTRY:
                raise

        cursor.execute(
            """
            SELECT user_id, node_id, access_method, result
            FROM access_attempts WHERE event_id = %s
            """,
            (request_id,),
        )
        existing = cursor.fetchone()
        same_request = (
            existing is not None
            and existing["user_id"] == (user["id"] if user else None)
            and existing["node_id"] == node_id
            and existing["access_method"] == access_method
            and existing["result"] == result
        )
        if not same_request:
            raise InvalidRequest(
                f"requestId {request_id!r} was already used for a different request."
            )
        # Same event retried by the node -- the row already exists, nothing to do.
