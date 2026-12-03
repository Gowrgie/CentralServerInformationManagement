import re
from dataclasses import dataclass
from datetime import datetime

from mysql.connector import Error, errorcode

from . import DOOR_CODES
from .database import open_database

UUID_PATTERN = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", re.IGNORECASE)
UTC_TIMESTAMP_PATTERN = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.([0-9]{1,3}))?Z"
)


class InvalidBatch(ValueError):
    """The batch has invalid input and can be corrected before retrying."""


@dataclass(frozen=True)
class Event:
    event_id: str
    user_id: int | None
    door: str
    occurred_at: datetime
    access_method: str
    result: str


def _parse_event(payload):
    if not isinstance(payload, dict):
        raise InvalidBatch("Each event must be an object.")

    event_id = payload.get("eventId")
    if not isinstance(event_id, str) or not UUID_PATTERN.fullmatch(event_id):
        raise InvalidBatch("eventId must be a UUID.")

    user_id = payload.get("userId")
    if user_id is not None:
        if (
            type(user_id) not in (int, float)
            or not 1 <= user_id <= 4_294_967_295
            or int(user_id) != user_id
        ):
            raise InvalidBatch("userId must be a positive database user ID or null.")
        user_id = int(user_id)

    door = payload.get("door")
    if door not in DOOR_CODES:
        raise InvalidBatch("door must be EXTERIOR or INTERIOR.")

    timestamp = payload.get("occurredAt")
    match = UTC_TIMESTAMP_PATTERN.fullmatch(timestamp) if isinstance(timestamp, str) else None
    if match is None or match[1][:4] < "1000":
        raise InvalidBatch("occurredAt must be an ISO 8601 UTC timestamp.")
    date_time, fraction = match.groups()
    try:
        occurred_at = datetime.fromisoformat(f"{date_time}.{(fraction or '').ljust(3, '0')}")
    except ValueError as error:
        raise InvalidBatch("occurredAt must be a valid UTC date and time.") from error

    access_method = payload.get("accessMethod")
    result = payload.get("result")
    for value in (access_method, result):
        if not isinstance(value, str) or not value.strip() or len(value) > 32:
            raise InvalidBatch("accessMethod and result must be non-empty strings up to 32 characters.")

    return Event(event_id.lower(), user_id, door, occurred_at, access_method, result)


def _store_event(cursor, event):
    try:
        cursor.execute(
            """
            INSERT INTO access_attempts (event_id, user_id, door_id, occurred_at, access_method, result)
            SELECT %s, %s, door_id, %s, %s, %s FROM doors WHERE code = %s
            """,
            (event.event_id, event.user_id, event.occurred_at, event.access_method, event.result, event.door),
        )
        return None if cursor.rowcount == 1 else "UNKNOWN_DOOR"
    except Error as error:
        if error.errno == errorcode.ER_NO_REFERENCED_ROW_2:
            return "UNKNOWN_USER"
        if error.errno != errorcode.ER_DUP_ENTRY:
            raise

    cursor.execute(
        """
        SELECT a.user_id, d.code, a.occurred_at, a.access_method, a.result
        FROM access_attempts a JOIN doors d ON d.door_id = a.door_id
        WHERE a.event_id = %s
        """,
        (event.event_id,),
    )
    stored = cursor.fetchone()
    if stored is None:
        raise RuntimeError("A previously recorded event could not be read.")

    original_payload = (event.user_id, event.door, event.occurred_at, event.access_method, event.result)
    return None if stored == original_payload else "EVENT_ID_CONFLICT"


def synchronize_events(events):
    """Record buffered access events and return confirmed IDs and per-event failures."""
    if not isinstance(events, list) or not 1 <= len(events) <= 100:
        raise InvalidBatch("events must be an array of 1 to 100 events.")
    batch = [_parse_event(payload) for payload in events]
    if len({event.event_id for event in batch}) != len(batch):
        raise InvalidBatch("Use each eventId once within a batch.")

    confirmed = []
    failed = []
    with open_database() as database, database.cursor() as cursor:
        for event in batch:
            error_code = _store_event(cursor, event)
            if error_code:
                failed.append({"eventId": event.event_id, "code": error_code})
            else:
                confirmed.append(event.event_id)
    return {"confirmed": confirmed, "failed": failed}
