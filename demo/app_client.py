"""Run with python3 -m demo.app_client from the repository root."""
from demo.support import check, demo_database
from src.authorization import Result
from src.request_flow import process_access_request


def main():
    with demo_database() as db:
        for user, door, expected in [
            (1, "EXTERIOR", Result.AUTHORIZED),
            (1, "INTERIOR", Result.NO_PERMISSION),
            (None, "EXTERIOR", Result.NOT_RECOGNIZED),
        ]:
            # Simulate the identity supplied by a verified session.
            decision = process_access_request(db, user, door, "mobile")
            print(f"Mobile | user={user} door={door} -> {decision.value}")
            check(decision == expected, "Unexpected mobile response")
        rows = db.execute("""
            SELECT requested_door_code, result FROM ACCESS_ATTEMPTS
            WHERE access_method = 'mobile' ORDER BY rowid
        """).fetchall()
        check(rows == [("EXTERIOR", "authorized"), ("INTERIOR", "no permission"),
                       ("EXTERIOR", "not recognized")], "Unexpected mobile audit records")
        print("Confirmed 3 mobile attempts in the central log")


if __name__ == "__main__":
    main()
