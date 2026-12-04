import sqlite3
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from test_authorization import Connection
from src.authorization import Result
from src.request_flow import process_access_request


class RequestFlowTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", factory=Connection)
        self.addCleanup(self.db.close)
        self.db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE USERS (user_id INT PRIMARY KEY);
            CREATE TABLE DOORS (door_id INT PRIMARY KEY, code TEXT UNIQUE);
            CREATE TABLE DOOR_PERMISSIONS (user_id INT, door_id INT);
            INSERT INTO USERS VALUES (1);
            INSERT INTO DOORS VALUES (1, 'EXTERIOR'), (2, 'INTERIOR');
            INSERT INTO DOOR_PERMISSIONS VALUES (1, 1);
        """)
        ddl = Path(__file__).resolve().parents[1] / "sql" / "create_access_attempts.sql"
        self.db.executescript(ddl.read_text().replace(" ENGINE=InnoDB", ""))

    def test_records_each_decision(self):
        cases = [
            (1, "EXTERIOR", "buttons", Result.AUTHORIZED, 1, 1),
            (1, "INTERIOR", "GUI", Result.NO_PERMISSION, 1, 2),
            (None, "EXTERIOR", "facial", Result.NOT_RECOGNIZED, None, 1),
            (99, "INTERIOR", "mobile", Result.NOT_RECOGNIZED, None, 2),
            (1, "UNCONFIGURED", "mobile", Result.SYSTEM_ERROR, 1, None),
        ]
        for user, door, method, result, stored_user, stored_door in cases:
            self.assertEqual(process_access_request(self.db, user, door, method), result)
            row = self.db.execute("""
                SELECT user_id, door_id, requested_door_code, access_method, result, occurred_at
                FROM ACCESS_ATTEMPTS ORDER BY rowid DESC LIMIT 1
            """).fetchone()
            self.assertEqual(row[:5], (stored_user, stored_door, door, method, result.value))
            self.assertIsInstance(datetime.fromisoformat(row[5]), datetime)
            self.assertFalse(self.db.in_transaction)
        count = self.db.execute("SELECT COUNT(DISTINCT event_id) FROM ACCESS_ATTEMPTS").fetchone()
        self.assertEqual(count, (len(cases),))

    def test_write_failure_withholds_grant(self):
        self.db.execute("DROP TABLE ACCESS_ATTEMPTS")
        with self.assertLogs("src.request_flow", level="ERROR"):
            result = process_access_request(self.db, 1, "EXTERIOR", "buttons")
        self.assertEqual(result, Result.SYSTEM_ERROR)

    def test_commit_failure_rolls_back_insert(self):
        with patch.object(self.db, "commit", side_effect=sqlite3.OperationalError), self.assertLogs():
            result = process_access_request(self.db, 1, "EXTERIOR", "buttons")
        self.assertEqual(result, Result.SYSTEM_ERROR)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM ACCESS_ATTEMPTS").fetchone(), (0,))
