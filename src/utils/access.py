from flask import current_app, g, request

from ..database import FetchMode, execute_query
from .errors import ApiError
from .sessions import read_session


# What people see when their account can't be used
STATUS_MESSAGES = {
    "waiting": "Your account is waiting for approval.",
    "declined": "Your request to use this system was declined. Ask an administrator if this is a mistake.",
    "inactive": "Your account was deactivated. Ask an administrator if this is a mistake.",
}


# ---- Who can use a route. Every route needs one of these, or it is refused.

def _allow(*roles):
    def mark(view):
        view.allowed_roles = roles
        return view
    return mark


for_everyone = _allow("everyone")  # also without signing in
for_teachers = _allow("teacher", "admin")  # an admin can teach their own classes
for_admins = _allow("admin")


def for_deleted_classes(view):
    """The class in the address is one that its teacher deleted."""
    view.is_for_deleted = True
    return view


def get_current_user_id() -> int:
    """The ID of the logged in user. It is set by check_access, which runs before the route."""
    return g.user["id"]


def check_status(status: str):
    if status != "active":
        raise ApiError(STATUS_MESSAGES[status], 403, code=status)


def check_access():
    """Runs before every request, so removing access works right away."""
    view = current_app.view_functions.get(request.endpoint)
    # The React files have no blueprint. Everything under /api/ must have a rule.
    if request.blueprint is None and not (request.url_rule and request.url_rule.rule.startswith("/api/")):
        return
    allowed = getattr(view, "allowed_roles", None)
    if allowed is None:
        current_app.logger.error("No access rule for %s, so it is refused.", request.endpoint)
        raise ApiError("You can't use this.", 403)
    if "everyone" in allowed:
        return

    user = read_session(request.cookies.get("auth_token"))
    if user is None:
        raise ApiError("Please log in to continue.", 401)
    check_status(user["status"])
    if user["role"] not in allowed:
        raise ApiError("Only administrators can do this.", 403, code="not_admin")
    g.user = user
    if "class_id" in request.view_args:
        _check_class(request.view_args["class_id"], getattr(view, "is_for_deleted", False))


def _check_class(class_id: int, is_deleted: bool):
    """
    Every route with a class in its address passes here, so an ID never gives access to the class
    of someone else. Other IDs, such as the one of an assessment, are looked up inside that class.
    """
    found = execute_query(
        f"SELECT 1 FROM classes WHERE id = %s AND teacher_id = %s AND deleted_at IS {'NOT NULL' if is_deleted else 'NULL'}",
        (class_id, get_current_user_id()), FetchMode.ONE
    )
    # Same answer for "does not exist", "deleted" and "not yours", so nothing is leaked
    if not found:
        raise ApiError("This class is not in your deleted classes." if is_deleted else "Class not found.", 404)


def require_json_object():
    """Every route that reads JSON expects an object, not a list or a single value."""
    if request.is_json and request.blueprint and request.content_length:
        if not isinstance(request.get_json(), dict):
            raise ApiError("The request is not in the right format.")
