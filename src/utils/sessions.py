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


def start_session(user_id: int) -> str:
    """Store a new login and return its token."""
    session_id = uuid4().hex
    expires_at = datetime.now(timezone.utc) + SESSION_LENGTH
    with db_cursor() as cursor:
        cursor.execute("DELETE FROM login_sessions WHERE expires_at < now()")
        cursor.execute(
            "INSERT INTO login_sessions (id, user_id, expires_at) VALUES (%s, %s, %s)",
            (session_id, user_id, expires_at)
        )
    payload = {"session_id": session_id, "user_id": user_id, "exp": expires_at}
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def _read_token(token: str | None) -> dict | None:
    try:
        return jwt.decode(
            token, SECRET_KEY, algorithms=["HS256"], options={"require": ["exp", "session_id", "user_id"]}
        )
    except jwt.InvalidTokenError:
        return None


def read_session(token: str | None) -> dict | None:
    """
    Return the user of a token, or None if it is invalid, expired or signed out. The
    role and status come from the database every time, so a change works right away.
    """
    login = _read_token(token)
    if login is None:
        return None
    return execute_query(
        "SELECT users.id, email, users.name, picture, role, status, faculty_id, d.name AS department "
        "FROM login_sessions JOIN users ON users.id = user_id LEFT JOIN departments d ON d.id = users.department_id "
        "WHERE login_sessions.id = %s AND user_id = %s AND expires_at > now()",
        params=(login["session_id"], login["user_id"]),
        fetch=FetchMode.ONE,
        as_dict=True
    )


def end_session(token: str | None):
    login = _read_token(token)
    if login is not None:
        execute_query("DELETE FROM login_sessions WHERE id = %s", params=(login["session_id"],))
