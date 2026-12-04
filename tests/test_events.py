import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from uuid import uuid4

from server.database import open_database
from server.events import InvalidBatch, synchronize_events
from server.users import create_user


def make_event(**overrides):
    return {
        "eventId": str(uuid4()),
        "userId": None,
        "door": "EXTERIOR",
        "occurredAt": "2026-12-02T16:00:00Z",
        "accessMethod": "BUTTONS",
        "result": "DENIED",
        **overrides,
    }


class EventSyncTest(unittest.TestCase):
    def setUp(self):
        self.database = open_database()
        self.addCleanup(self.database.close)

    def stored_events(self, events):
        placeholders = ", ".join(["%s"] * len(events))
        with self.database.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT a.event_id, a.user_id, d.code, a.occurred_at, a.result
                FROM access_attempts a JOIN doors d ON d.door_id = a.door_id
                WHERE a.event_id IN ({placeholders})
                """,
                tuple(event["eventId"] for event in events),
            )
            return cursor.fetchall()

    def test_replayed_batch_confirms_same_events_and_only_adds_new_ones(self):
        user = create_user(self.database, str(uuid4()), permissions=["INTERIOR"])
        exterior = make_event()
        interior = make_event(
            userId=user["id"], door="INTERIOR", result="OPENED", occurredAt="2026-12-02T16:00:00.1Z"
        )
        batch = [exterior, interior]
        receipt = {"confirmed": [event["eventId"] for event in batch], "failed": []}
        self.assertEqual(synchronize_events(batch), receipt)
        self.assertEqual(len(self.stored_events(batch)), 2)
        self.assertEqual(synchronize_events(batch), receipt)

        stored = self.stored_events(batch)
        self.assertEqual(len(stored), 2)
        self.assertIn(
            (interior["eventId"], user["id"], "INTERIOR", datetime(2026, 12, 2, 16, 0, 0, 100_000), "OPENED"),
            stored,
        )

        new_event = make_event()
        self.assertEqual(
            synchronize_events([exterior, new_event]),
            {"confirmed": [exterior["eventId"], new_event["eventId"]], "failed": []},
        )
        self.assertEqual(len(self.stored_events([*batch, new_event])), 3)

    def test_concurrent_retries_only_insert_once(self):
        event = make_event()
        with ThreadPoolExecutor(max_workers=2) as executor:
            receipts = list(executor.map(synchronize_events, ([event], [event])))
        receipt = {"confirmed": [event["eventId"]], "failed": []}
        self.assertEqual(receipts, [receipt, receipt])
        self.assertEqual(len(self.stored_events([event])), 1)

    def test_conflicting_event_id_preserves_original(self):
        event = make_event()
        synchronize_events([event])
        receipt = synchronize_events([{**event, "result": "OPENED"}])
        self.assertEqual(receipt, {
            "confirmed": [],
            "failed": [{"eventId": event["eventId"], "code": "EVENT_ID_CONFLICT"}],
        })
        (stored,) = self.stored_events([event])
        self.assertEqual(stored[-1], "DENIED")

    def test_malformed_batch_rejected_before_writing(self):
        first = make_event()
        second = make_event(occurredAt="2026-02-30T16:00:00Z")
        with self.assertRaises(InvalidBatch):
            synchronize_events([first, second])
        self.assertEqual(self.stored_events([first, second]), [])
