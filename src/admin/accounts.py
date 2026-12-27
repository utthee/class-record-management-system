import psycopg2
from flask import current_app, g
from psycopg2.errors import UniqueViolation

from config import SCHOOL_EMAIL_DOMAIN
from ..database import FetchMode, db_cursor, execute_query
from ..grades.class_grades import fetch_dicts
from ..utils.change_log import add_to_log, find_changes
from ..utils.errors import ApiError

USER_FIELDS = ("role", "status", "faculty_id", "department")
# department is the name, for the change log and the browser. The table has its ID
USERS = "SELECT u.*, (SELECT name FROM departments d WHERE d.id = u.department_id) AS department FROM users u"

# What an admin can do with an account: (from, to) -> name in the change log
STATUS_CHANGES = {
    ("waiting", "active"): "approve",
    ("waiting", "declined"): "decline",
    ("declined", "active"): "approve",
    ("active", "inactive"): "deactivate",
    ("inactive", "active"): "reactivate",
}


def is_school_email(email) -> bool:
    if not isinstance(email, str):
        return False
    name, _, domain = email.strip().lower().rpartition("@")
    return bool(name) and "@" not in name and " " not in name and domain == SCHOOL_EMAIL_DOMAIN


def add_user(cursor, email: str) -> dict:
    """Add a teacher who has not signed in yet. They wait until they are updated."""
    if not is_school_email(email):
        raise ApiError(f"Enter an email that ends in @{SCHOOL_EMAIL_DOMAIN}.")
    cursor.execute("INSERT INTO users (email) VALUES (lower(%s)) RETURNING *, NULL AS department", (email.strip(),))
    return cursor.fetchone()


def update_user(cursor, user: dict, action: str, new: dict, changed_by: str | None = None) -> dict:
    """Change a user and add it to the log. `user` must be locked by this transaction."""
    changes = find_changes(user, {**user, **new}, USER_FIELDS)
    if not changes:
        return user
    updated = {**user, **new}
    cursor.execute(
        "UPDATE users SET role = %s, status = %s, faculty_id = %s, department_id = %s WHERE id = %s",
        (updated["role"], updated["status"], updated["faculty_id"], updated["department_id"], user["id"])
    )
    if user["status"] in ("declined", "inactive") and updated["status"] == "active":
        # Logins from before the account was closed must not work again
        cursor.execute("DELETE FROM login_sessions WHERE user_id = %s", (user["id"],))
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


# ---- For the Admin area

def lock_admins(cursor) -> list[int]:
    """
    Lock every active admin until the change is saved, so two admins can't remove each
    other at the same moment. The signed-in admin is checked again after the wait.
    """
    cursor.execute("SELECT id FROM users WHERE role = 'admin' AND status = 'active' ORDER BY id FOR UPDATE")
    admins = [row["id"] if isinstance(row, dict) else row[0] for row in cursor.fetchall()]
    if g.user["id"] not in admins:
        raise ApiError("Only administrators can do this.", 403, code="not_admin")
    return admins


def _lock_user(cursor, user_id: int) -> dict:
    cursor.execute(f"{USERS} WHERE id = %s FOR UPDATE", (user_id,))
    user = cursor.fetchone()
    if user is None:
        raise ApiError("This person was not found.", 404)
    return user


def _public(user: dict) -> dict:
    return {field: user[field] for field in ("id", "email", "name", "role", "status", "faculty_id", "department_id", "department")}


def _keep_an_admin(admins: list[int], user: dict):
    if admins == [user["id"]]:
        raise ApiError("This is the last active admin. Make someone else an admin first.", 409)


def _read_details(cursor, faculty_id, department_id) -> dict:
    faculty_id = "" if faculty_id is None else faculty_id
    if not isinstance(faculty_id, str) or len(faculty_id.strip()) > 10:
        raise ApiError("Faculty ID can't be longer than 10 characters.")
    department = None
    if department_id is not None:
        found = fetch_dicts(cursor, "SELECT name FROM departments WHERE id = %s FOR SHARE", (department_id if type(department_id) is int else 0,))
        if not found:
            raise ApiError("This department was not found.", 404)
        department = found[0]["name"]
    return {"faculty_id": faculty_id.strip() or None, "department_id": department_id, "department": department}


def get_users() -> list[dict]:
    """Everyone who asked for access or was added. Has no class or score details."""
    return execute_query(
        "SELECT u.id, email, u.name, role, status, faculty_id, department_id, d.name AS department, "
        "(SELECT count(*) FROM classes WHERE teacher_id = u.id AND deleted_at IS NULL) AS class_count "
        "FROM users u LEFT JOIN departments d ON d.id = u.department_id ORDER BY lower(COALESCE(u.name, email)), u.id",
        fetch=FetchMode.ALL,
        as_dict=True
    )


def add_teacher(email, faculty_id, department_id) -> dict:
    """Approve someone before their first login."""
    try:
        with db_cursor(as_dict=True) as cursor:
            lock_admins(cursor)
            details = _read_details(cursor, faculty_id, department_id)
            user = add_user(cursor, email)
            return _public(update_user(cursor, user, "add_teacher", {"status": "active", **details}))
    except UniqueViolation as e:
        if e.diag.constraint_name == "users_faculty_id_key":
            raise ApiError("Another teacher already has this Faculty ID.", 409)
        raise ApiError("This person is already in the list. Search for their email.", 409)


def change_status(user_id: int, status) -> dict:
    with db_cursor(as_dict=True) as cursor:
        admins = lock_admins(cursor)
        user = _lock_user(cursor, user_id)
        if user["id"] == g.user["id"]:
            raise ApiError("You can't change the status of your own account.", 403)
        action = STATUS_CHANGES.get((user["status"], status))
        if action is None:
            raise ApiError("This can't be done anymore, because the account has changed. Refresh the page.", 409)
        if status == "inactive":
            _keep_an_admin(admins, user)
        return _public(update_user(cursor, user, action, {"status": status}))


def change_role(user_id: int, role) -> dict:
    if role not in ("teacher", "admin"):
        raise ApiError("Choose teacher or admin.")
    with db_cursor(as_dict=True) as cursor:
        admins = lock_admins(cursor)
        user = _lock_user(cursor, user_id)
        if user["id"] == g.user["id"]:
            raise ApiError("You can't change your own role.", 403)
        if user["status"] != "active":
            raise ApiError("Only active accounts can get another role.", 409)
        if role == "teacher":
            _keep_an_admin(admins, user)
        return _public(update_user(cursor, user, "change_role", {"role": role}))


def change_details(user_id: int, faculty_id, department_id) -> dict:
    try:
        with db_cursor(as_dict=True) as cursor:
            lock_admins(cursor)
            details = _read_details(cursor, faculty_id, department_id)
            return _public(update_user(cursor, _lock_user(cursor, user_id), "change_details", details))
    except UniqueViolation:
        raise ApiError("Another teacher already has this Faculty ID.", 409)
