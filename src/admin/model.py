from flask import current_app

import psycopg2

from config import SCHOOL_EMAIL_DOMAIN
from ..database import FetchMode, execute_query
from ..utils.change_log import add_to_log, find_changes
from ..utils.errors import ApiError

USER_FIELDS = ("role", "status", "faculty_id", "department")


def is_school_email(email) -> bool:
    if not isinstance(email, str):
        return False
    name, _, domain = email.strip().lower().rpartition("@")
    return bool(name) and "@" not in name and " " not in name and domain == SCHOOL_EMAIL_DOMAIN


def add_user(cursor, email: str) -> dict:
    """Add a teacher who has not signed in yet. They wait until they are updated."""
    if not is_school_email(email):
        raise ApiError(f"Enter an email that ends in @{SCHOOL_EMAIL_DOMAIN}.")
    cursor.execute("INSERT INTO users (email) VALUES (lower(%s)) RETURNING *", (email.strip(),))
    return cursor.fetchone()


def update_user(cursor, user: dict, action: str, new: dict, changed_by: str | None = None) -> dict:
    """Change a user and add it to the log. `user` must be locked by this transaction."""
    changes = find_changes(user, {**user, **new}, USER_FIELDS)
    if not changes:
        return user
    updated = {**user, **new}
    cursor.execute(
        "UPDATE users SET role = %s, status = %s, faculty_id = %s, department = %s WHERE id = %s",
        (*(updated[field] for field in USER_FIELDS), user["id"])
    )
    if user["status"] in ("declined", "inactive") and updated["status"] == "active":
        # Logins from before the account was closed must not work again
        cursor.execute("DELETE FROM login_session WHERE user_id = %s", (user["id"],))
    add_to_log(cursor, action, user["email"], changes, changed_by)
    return updated


def warn_without_admin():
    """Runs when the app starts, because without an admin nobody can approve teachers."""
    try:
        found = execute_query("SELECT 1 FROM users WHERE role = 'admin' AND status = 'active' LIMIT 1", fetch=FetchMode.ONE)
        warning = None if found else (
            "THERE IS NO ACTIVE ADMIN. Nobody can approve teachers.\n"
            'Run this: flask make-admin name@g.msuiit.edu.ph --by "Your name"'
        )
    except psycopg2.Error:
        warning = (
            "COULD NOT CHECK FOR AN ACTIVE ADMIN. Is PostgreSQL running, and were all\n"
            "files in database/migrations run on this database?"
        )
    if warning:
        line = "=" * 70
        current_app.logger.warning("\n%s\n%s\n%s", line, warning, line)
