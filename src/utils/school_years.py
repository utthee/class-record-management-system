"""School years: which ones teachers can create classes in. Each year has all three terms."""
import re
from datetime import datetime, timedelta, timezone

from ..database import FetchMode, execute_query

PHILIPPINE_TIME = timezone(timedelta(hours=8))
FIRST_MONTH = 8  # August. The browser uses the same month, see currentTerm() in classes.js


def next_year(academic_year: str) -> str:
    """2027-2028 after 2026-2027."""
    start = int(academic_year[:4]) + 1
    return f"{start}-{start + 1}"


def is_school_year(value) -> bool:
    """Two years in a row, such as 2026-2027."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{4}", value):
        return False
    return int(value[5:]) == int(value[:4]) + 1


def current_year(today=None) -> str:
    today = today or datetime.now(PHILIPPINE_TIME)
    start = today.year if today.month >= FIRST_MONTH else today.year - 1
    return f"{start}-{start + 1}"


def get_school_years() -> list[str]:
    """The newest first."""
    rows = execute_query("SELECT DISTINCT academic_year FROM offering_schedule ORDER BY academic_year DESC", fetch=FetchMode.ALL)
    return [year for (year,) in rows]
