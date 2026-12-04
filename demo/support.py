"""In-process demo transport. Each run owns a fresh SQLite database."""
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from src.request_flow import log_attempt


class DemoCursor(sqlite3.Cursor):
    def execute(self, sql, parameters=()):
        return super().execute(sql.replace("%s", "?"), parameters)


class DemoConnection(sqlite3.Connection):
    def cursor(self):
        return super().cursor(factory=DemoCursor)


@contextmanager
def demo_database():
    with closing(sqlite3.connect(":memory:", factory=DemoConnection)) as db:
        db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE USERS (user_id INT PRIMARY KEY);
            CREATE TABLE DOORS (door_id INT PRIMARY KEY, code TEXT UNIQUE);
            CREATE TABLE DOOR_PERMISSIONS (
                user_id INT, door_id INT, PRIMARY KEY (user_id, door_id)
            );
            INSERT INTO USERS VALUES (1);
            INSERT INTO DOORS VALUES (10, 'EXTERIOR'), (20, 'INTERIOR');
            INSERT INTO DOOR_PERMISSIONS VALUES (1, 10);
        """)
        ddl = Path(__file__).resolve().parents[1] / "sql/create_access_attempts.sql"
        db.executescript(ddl.read_text().replace(" ENGINE=InnoDB", ""))
        yield db


def demo_sync(db, event):
    """Provisional receipt adapter until the CSIM-13 service is available."""
    event_id, user_id, occurred_at, door, method, result = event
    try:
        with db:
            log_attempt(db, event_id, user_id, occurred_at, door, method, result)
    except sqlite3.IntegrityError:
        stored = db.execute("""
            SELECT user_id, occurred_at, requested_door_code, access_method, result
            FROM ACCESS_ATTEMPTS WHERE event_id = ?
        """, (event_id,)).fetchone()
        if stored != (user_id, occurred_at, door, method, result.value):
            raise
    return event_id


def check(condition, message):
    if not condition:
        raise RuntimeError(message)
