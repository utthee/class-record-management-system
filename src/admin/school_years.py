"""Admins open and remove school years. Teachers create classes only in years that are open."""
from psycopg2.errors import ForeignKeyViolation, UniqueViolation

from ..database import FetchMode, db_cursor, execute_query
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from ..utils.school_years import current_year, get_school_years, is_school_year, next_year
from .model import lock_admins

FIRST_YEAR = 2000
YEARS_AHEAD = 5  # a typo such as 2207-2208 must not become the year that every new class starts with


def get_years() -> dict:
    """Every school year with its number of classes, and the one to add next."""
    years = execute_query(
        "SELECT o.academic_year, "
        "count(*) FILTER (WHERE s.deleted_at IS NULL AND s.section_code IS NOT NULL) AS class_count, "
        "count(*) FILTER (WHERE s.deleted_at IS NOT NULL) AS deleted_count "
        "FROM (SELECT DISTINCT academic_year FROM offering_schedule) o LEFT JOIN section s USING (academic_year) "
        "GROUP BY o.academic_year ORDER BY o.academic_year DESC",
        fetch=FetchMode.ALL, as_dict=True
    )
    current = current_year()
    names = [year["academic_year"] for year in years if is_school_year(year["academic_year"])]
    is_missing = current not in names
    return {
        "years": years,
        "current_year": current,
        "is_current_missing": is_missing,
        "next_year": current if is_missing else next_year(max(names)),
    }


def add_year(academic_year):
    academic_year = academic_year.strip() if isinstance(academic_year, str) else academic_year
    if not is_school_year(academic_year):
        raise ApiError(f"Enter two years in a row, such as {next_year(current_year())}.")
    start, latest = int(academic_year[:4]), int(current_year()[:4]) + YEARS_AHEAD
    if not FIRST_YEAR <= start <= latest:
        raise ApiError(f"The school year must be from {FIRST_YEAR}-{FIRST_YEAR + 1} to {latest}-{latest + 1}.")
    exists = ApiError(f"{academic_year} is already a school year.", 409)
    try:
        with db_cursor(as_dict=True) as cursor:
            lock_admins(cursor)
            if academic_year in get_school_years():
                raise exists
            cursor.executemany("INSERT INTO offering_schedule (academic_year, semester) VALUES (%s, %s)", [(academic_year, term) for term in (1, 2, 3)])
            add_to_log(cursor, "add_school_year", academic_year, {"year_status": ["not open", "open"]})
    except UniqueViolation:  # added in another way at the same moment
        raise exists


def remove_year(academic_year):
    if not isinstance(academic_year, str):
        raise ApiError("Choose a school year.")
    try:
        with db_cursor(as_dict=True) as cursor:
            lock_admins(cursor)
            cursor.execute("SELECT count(*) AS used, count(deleted_at) AS deleted FROM section WHERE academic_year = %s", (academic_year,))
            found = cursor.fetchone()
            if found["used"]:
                deleted = f", including {found['deleted']} deleted" if found["deleted"] else ""
                classes = "1 class" if found["used"] == 1 else f"{found['used']} classes"
                raise ApiError(f"{academic_year} is used by {classes}{deleted}, so it can't be removed.", 409)
            cursor.execute("DELETE FROM offering_schedule WHERE academic_year = %s", (academic_year,))
            if cursor.rowcount == 0:
                raise ApiError("This school year was not found.", 404)
            add_to_log(cursor, "remove_school_year", academic_year, {"year_status": ["open", "not open"]})
    except ForeignKeyViolation:  # a teacher created a class in it just now
        raise ApiError(f"{academic_year} is used by a class now, so it can't be removed.", 409)
