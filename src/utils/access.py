from typing import NamedTuple

import jwt
from flask import g, request

from config import SECRET_KEY
from ..database import FetchMode, execute_query
from .errors import ApiError
from .general import convert_semester_value, get_current_user_id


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

    token = request.cookies.get("auth_token")
    try:
        g.user_id = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])["user_id"]
    except (jwt.InvalidTokenError, KeyError):
        raise ApiError("Please log in to continue.", 401)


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
