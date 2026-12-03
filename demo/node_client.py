"""Run with python3 -m demo.node_client from the repository root."""
from datetime import datetime, timezone
from uuid import uuid4

from demo.support import check, demo_database, demo_sync
from src.authorization import Result
from src.request_flow import process_access_request


def main():
    with demo_database() as db:
        for door, method, expected in [
            ("EXTERIOR", "buttons", Result.AUTHORIZED),
            ("INTERIOR", "facial", Result.NO_PERMISSION),
        ]:
            decision = process_access_request(db, 1, door, method)
            print(f"Node {door} | {method} -> {decision.value}")
            check(decision == expected, "Unexpected authorization response")

        # A previously observed outcome is buffered during disconnection.
        event_id = str(uuid4())
        timestamp = datetime.now(timezone.utc).replace(tzinfo=None).isoformat(" ")
        queue = [(event_id, 1, timestamp, "INTERIOR", "GUI", Result.NO_PERMISSION)]
        print(f"Offline | buffered {event_id}")
        demo_sync(db, queue[0])  # Server commits, but the first receipt is lost.
        print("Reconnected | first receipt lost; retrying the original event")
        receipt = demo_sync(db, queue[0])
        check(receipt == queue[0][0], "Receipt does not match the pending event")
        queue.pop()
        rows = db.execute("""
            SELECT occurred_at FROM ACCESS_ATTEMPTS WHERE event_id = ?
        """, (event_id,)).fetchall()
        check(rows == [(timestamp,)], "Retry duplicated or changed the original event")
        check(db.execute("SELECT COUNT(*) FROM ACCESS_ATTEMPTS").fetchone() == (3,),
              "Expected two live attempts and one synchronized event")
        print(f"Confirmed {receipt} | queue empty | 3 central records")


if __name__ == "__main__":
    main()
