"""Mobile sign-in and session validation against the central server (CSIM-9).

A session lets the mobile app authenticate once and then request access
repeatedly without resending credentials. The session only grants what the
underlying user already has permission for -- it does not itself store
permissions -- so `resolve_session` re-reads the user's current record on
every call. If the user is deactivated or re-permissioned after signing in,
that takes effect on the very next request, without needing to revoke the
session itself.

Note: sessions are kept in an in-memory dictionary, so they do not survive
a server restart and would not be shared across multiple server processes.
That's fine for this project's single-process lab server; a real multi-
server deployment would need a shared store (e.g. a sessions table) instead.
"""
import secrets
from datetime import datetime, timedelta, timezone

from .database import open_database
from .users import find_user_by_identifier

SESSION_TTL = timedelta(hours=8)

# {token: {"identifier": str, "expires_at": datetime}}
_SESSIONS = {}


class SignInError(ValueError):
    """The identifier is missing, unknown, or belongs to an inactive user."""


def sign_in(identifier):
    """Start a session for an already-identified user and return its token.

    The caller (the mobile app, after its own on-device identity check) is
    trusted to supply the right identifier; this only confirms that user
    exists and is active before issuing a session.
    """
    if not isinstance(identifier, str) or not identifier.strip():
        raise SignInError("identifier is required.")

    with open_database() as database:
        user = find_user_by_identifier(database, identifier)

    if user is None:
        raise SignInError("Unknown user.")
    if not user["is_active"]:
        raise SignInError("User is deactivated.")

    token = secrets.token_urlsafe(32)
    _SESSIONS[token] = {
        "identifier": identifier,
        "expires_at": datetime.now(timezone.utc) + SESSION_TTL,
    }
    return token


def end_session(token):
    """Invalidate a session early (e.g. on sign-out). Safe to call twice."""
    _SESSIONS.pop(token, None)


def resolve_session(token):
    """Return the current user record for a valid, unexpired session token.

    Returns None for a missing, expired, or otherwise invalid token. The
    user's permissions and active status are re-read from the database on
    every call, so a permission change or deactivation takes effect
    immediately without the session itself being revoked.
    """
    session = _SESSIONS.get(token)
    if session is None:
        return None
    if session["expires_at"] <= datetime.now(timezone.utc):
        del _SESSIONS[token]
        return None

    with open_database() as database:
        user = find_user_by_identifier(database, session["identifier"])

    if user is None or not user["is_active"]:
        del _SESSIONS[token]
        return None
    return user
