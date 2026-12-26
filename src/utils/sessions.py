"""
Logins are stored in the database, so signing out ends them on the server too.
The cookie holds a signed token with the ID of the login.
"""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from config import SECRET_KEY
from ..database import FetchMode, db_cursor, execute_query

SESSION_LENGTH = timedelta(hours=4)


def start_session(user_id: int, email: str) -> str:
    """Store a new login and return its token."""
    session_id = uuid4().hex
    expires_at = datetime.now(timezone.utc) + SESSION_LENGTH
    with db_cursor() as cursor:
        cursor.execute("DELETE FROM login_session WHERE expires_at < now()")
        cursor.execute(
            "INSERT INTO login_session (id, user_id, expires_at) VALUES (%s, %s, %s)",
            (session_id, user_id, expires_at)
        )
    payload = {"session_id": session_id, "user_id": user_id, "email": email, "exp": expires_at}
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def _read_token(token: str | None) -> dict | None:
    try:
        return jwt.decode(
            token, SECRET_KEY, algorithms=["HS256"], options={"require": ["exp", "session_id", "user_id", "email"]}
        )
    except jwt.InvalidTokenError:
        return None


def read_session(token: str | None) -> dict | None:
    """Return the user of a token, or None if it is invalid, expired or signed out."""
    user = _read_token(token)
    if user is None:
        return None
    is_active = execute_query(
        "SELECT 1 FROM login_session WHERE id = %s AND user_id = %s AND expires_at > now()",
        params=(user["session_id"], user["user_id"]),
        fetch=FetchMode.ONE
    )
    return user if is_active else None


def end_session(token: str | None):
    user = _read_token(token)
    if user is not None:
        execute_query("DELETE FROM login_session WHERE id = %s", params=(user["session_id"],))
