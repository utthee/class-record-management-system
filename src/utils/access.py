from typing import NamedTuple

from flask import g, request

from config import TEACHER_EMAILS
from ..database import FetchMode, execute_query
from .errors import ApiError
from .general import convert_semester_value, get_current_user_id
from .sessions import read_session


def is_teacher(email) -> bool:
    return isinstance(email, str) and email.lower() in TEACHER_EMAILS


class Section(NamedTuple):
    section_code: str
    subject_code: str
    academic_year: str
    semester: str


def require_login():
    """
    Runs before every request. Every blueprint route needs a valid login,
    except the ones used to log in. The React files have no blueprint.
    """
    if request.blueprint in (None, "authenticate"):
        return

    user = read_session(request.cookies.get("auth_token"))
    if user is None:
        raise ApiError("Please log in to continue.", 401)
    g.user_id = user["user_id"]

    # Checked every time, so removing a teacher works without waiting for a new login
    if not is_teacher(user["email"]):
        raise ApiError("This account is not on the approved teacher list.", 403)


def require_json_object():
    """Every route that reads JSON expects an object, not a list or a single value."""
    if request.is_json and request.blueprint and request.content_length:
        if not isinstance(request.get_json(), dict):
            raise ApiError("The request is not in the right format.")


def get_owned_section(values) -> Section:
    """
    Read the section from the request values and make sure it belongs to the
    current user. Accepts both naming styles used by the frontend.
    """
    section = Section(
        section_code=values.get("section_code") or values.get("sec_code"),
        subject_code=values.get("subject_code") or values.get("sub_code"),
        academic_year=values.get("academic_year") or values.get("a_year"),
        semester=convert_semester_value(values.get("semester") or values.get("sem")),
    )
    owned = execute_query(
        "SELECT 1 FROM section WHERE section_code = %s AND subject_code = %s "
        "AND academic_year = %s AND semester = %s AND user_id = %s",
        params=(*section, get_current_user_id()),
        fetch=FetchMode.ONE,
    )
    # Same answer for "does not exist" and "not yours", so nothing is leaked.
    if not owned:
        raise ApiError("Section not found.", 404)
    return section
