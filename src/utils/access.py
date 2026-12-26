from typing import NamedTuple

from flask import current_app, g, request

from ..database import FetchMode, execute_query
from .errors import ApiError
from .general import convert_semester_value, get_current_user_id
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


class Section(NamedTuple):
    section_code: str
    subject_code: str
    academic_year: str
    semester: str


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


def require_json_object():
    """Every route that reads JSON expects an object, not a list or a single value."""
    if request.is_json and request.blueprint and request.content_length:
        if not isinstance(request.get_json(), dict):
            raise ApiError("The request is not in the right format.")


def read_section(values) -> Section:
    """Read the section from the request values. Accepts both naming styles used by the frontend."""
    return Section(
        section_code=values.get("section_code") or values.get("sec_code"),
        subject_code=values.get("subject_code") or values.get("sub_code"),
        academic_year=values.get("academic_year") or values.get("a_year"),
        semester=convert_semester_value(values.get("semester") or values.get("sem")),
    )


def get_owned_section(values) -> Section:
    """
    Read the section from the request values and make sure it belongs to the
    current user and is not deleted.
    """
    section = read_section(values)
    owned = execute_query(
        "SELECT 1 FROM section WHERE section_code = %s AND subject_code = %s "
        "AND academic_year = %s AND semester = %s AND user_id = %s AND deleted_at IS NULL",
        params=(*section, get_current_user_id()),
        fetch=FetchMode.ONE,
    )
    # Same answer for "does not exist", "deleted" and "not yours", so nothing is leaked.
    if not owned:
        raise ApiError("Section not found.", 404)
    return section
