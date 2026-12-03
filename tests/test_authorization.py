import sqlite3
import unittest

from src.authorization import authorize


class Cursor(sqlite3.Cursor):
    """Adapt the MySQL parameter style for the in-memory test database."""
    def execute(self, sql, parameters=()):
        return super().execute(sql.replace("%s", "?"), parameters)


class Connection(sqlite3.Connection):
    def cursor(self):
        return super().cursor(factory=Cursor)


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", factory=Connection)
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE USERS (user_id INTEGER PRIMARY KEY);
            CREATE TABLE DOORS (door_id INTEGER PRIMARY KEY, code TEXT UNIQUE);
            CREATE TABLE DOOR_PERMISSIONS (
                user_id INTEGER, door_id INTEGER, PRIMARY KEY (user_id, door_id)
            );
            INSERT INTO USERS VALUES (1), (2);
            INSERT INTO DOORS VALUES (10, 'EXTERIOR'), (20, 'INTERIOR');
            INSERT INTO DOOR_PERMISSIONS VALUES (1, 10), (2, 20);
        """)

    def test_decisions(self):
        for user, door, expected in [
            (1, "EXTERIOR", "authorized"),
            (1, "INTERIOR", "no permission"),
            (2, "EXTERIOR", "no permission"),
            (2, "INTERIOR", "authorized"),
            (99, "EXTERIOR", "not recognized"),
            (None, "EXTERIOR", "not recognized"),
            (1, "UNKNOWN", "system error"),
        ]:
            with self.subTest(user=user, door=door):
                self.assertEqual(authorize(self.db, user, door).value, expected)

    def test_database_failure(self):
        self.db.close()
        with self.assertLogs("src.authorization", level="ERROR"):
            self.assertEqual(authorize(self.db, 1, "EXTERIOR").value, "system error")
