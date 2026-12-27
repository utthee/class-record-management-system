"""
Grading scales: the lowest percentage of each passing grade, from 1.00 to 3.00.

- 5.00 always starts at 0. Each grade ends where the better one starts, and every lowest
  percentage must be lower than the one before it. So a scale can't have a gap or an overlap.
- Percentages have two decimals, because the percentage of a student is rounded to two.
- A class gets a copy of the school default when it is created. Changing the default later
  does not touch it. The database checks every scale too, with is_grading_scale().
"""
import hashlib
import json
from decimal import Decimal
from math import isfinite

from ..database import db_cursor
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from .class_grades import get_class_label, lock_class, read_grades
from .grade_rules import FAILING_GRADE, PASSING_GRADES, find_final_grade

SWITCHED_OFF = "Custom grading scales are turned off. Ask an administrator."


def read_scale(values) -> list[Decimal]:
    """Check the lowest percentages of a form. The errors are per grade: {"1.25": message}."""
    if not isinstance(values, list) or len(values) != len(PASSING_GRADES):
        raise ApiError(f"A grading scale needs the lowest percentage of {len(PASSING_GRADES)} grades.")
    scale, errors = [], {}
    for grade, value in zip(PASSING_GRADES, values):
        # In Python, True counts as a number, and JSON can contain NaN and Infinity
        is_number = isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)
        if not is_number or not 0 <= value <= 100:
            errors[str(grade)] = "Enter a number from 0 to 100"
            scale.append(None)
            continue
        number = Decimal(str(value))
        if number != round(number, 2):
            errors[str(grade)] = "Use up to two decimals"
        elif number == 0:
            errors[str(grade)] = f"Must be above 0, because {FAILING_GRADE} starts there"
        elif scale and scale[-1] is not None and number >= scale[-1]:
            better = PASSING_GRADES[len(scale) - 1]
            errors[str(grade)] = f"Must be lower than {plain(scale[-1])}, where {better} starts"
        scale.append(round(number, 2))
    if errors:
        grade, message = next(iter(errors.items()))
        raise ApiError(f"{grade}: {message}.", data={"errors": errors})
    return scale


def plain(number: Decimal) -> str:
    """98.00 as 98, and 61.50 as 61.5."""
    text = f"{number:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def as_text(scale) -> str:
    """The scale in one line, for the change log."""
    return ", ".join(f"{grade} from {plain(lowest)}" for grade, lowest in zip(PASSING_GRADES, scale))


def as_numbers(scale) -> list[float]:
    """The scale as it is sent to the browser."""
    return [float(lowest) for lowest in scale]


def read_settings(cursor, lock: str = "") -> dict:
    """The school default, and whether teachers can change their own scale. lock is FOR SHARE or FOR UPDATE."""
    cursor.execute(f"SELECT grading_scale, can_customize_scale FROM school_settings {lock}")
    row = cursor.fetchone()
    return row if isinstance(row, dict) else {"grading_scale": row[0], "can_customize_scale": row[1]}


def find_status(scale, has_custom_scale: bool, default) -> str:
    """What a scale is called: "default", "custom", or "earlier" for a school default from before."""
    if scale == default:
        return "default"
    return "custom" if has_custom_scale else "earlier"


def describe_scale(cursor, class_id: int) -> dict:
    cursor.execute("SELECT grading_scale, has_custom_scale FROM classes WHERE id = %s", (class_id,))
    row = cursor.fetchone()
    if row is None:
        raise ApiError("Class not found.", 404)
    scale, has_custom_scale = row.values() if isinstance(row, dict) else row
    settings = read_settings(cursor)
    return {
        "minimums": as_numbers(scale),
        "status": find_status(scale, has_custom_scale, settings["grading_scale"]),
        "school_default": as_numbers(settings["grading_scale"]),
        "can_change": settings["can_customize_scale"],
    }


# ---- Changing the scale of a class

def _plan(cursor, class_id: int, new) -> dict:
    """Every grade that the new scale changes, and a token that is different if anything here changes."""
    cursor.execute("SELECT grading_scale, has_custom_scale FROM classes WHERE id = %s", (class_id,))
    old, had_custom_scale = cursor.fetchone()
    cursor.execute(
        "SELECT st.id, student_number, first_name, last_name FROM students st JOIN enrollments e ON e.student_id = st.id "
        "WHERE e.class_id = %s ORDER BY last_name, first_name, student_number",
        (class_id,)
    )
    students = cursor.fetchall()
    grades = {student: result.grade for student, result in read_grades(cursor, class_id).items()}
    changes, new_grades = [], {}
    for student_id, student_number, first_name, last_name in students:
        grade = grades.get(student_id)
        if grade is None or grade.percentage is None:
            continue
        after = find_final_grade(grade.percentage, new)
        if after != grade.final_grade:
            new_grades[student_id] = after
            changes.append({
                "student_number": student_number, "first_name": first_name, "last_name": last_name,
                "percentage": str(grade.percentage), "old": str(grade.final_grade), "new": str(after),
                "is_incomplete": grade.is_incomplete,  # then both are only the grade so far
            })
    seen = [as_numbers(old), as_numbers(new), changes]
    return {
        "old": old,
        "had_custom_scale": had_custom_scale,
        "changes": changes,
        "new_grades": new_grades,  # by the ID of the student
        "graded_count": sum(grade.percentage is not None for grade in grades.values()),
        "token": hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest(),
    }


def _check_allowed(settings):
    if not settings["can_customize_scale"]:
        raise ApiError(SWITCHED_OFF, 403, code="scales_switched_off")


def preview_scale(class_id: int, values) -> dict:
    new = read_scale(values)
    with db_cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        settings = read_settings(cursor)
        _check_allowed(settings)
        plan = _plan(cursor, class_id, new)
    if plan["old"] == new:
        raise ApiError("This is the scale that the class already has.", 409, code="same_scale")
    return {
        "changes": plan["changes"], "graded_count": plan["graded_count"], "token": plan["token"],
        "is_default": new == settings["grading_scale"],
    }


def save_scale(class_id: int, values, token) -> int:
    """
    Save the scale that the preview showed. A final grade is not stored: it follows from the
    scale, so every grade of the class changes together with this one row, or none does.
    Returns how many final grades changed.
    """
    new = read_scale(values)
    with db_cursor() as cursor:
        # Waits for scores that are being saved. The switch can't be turned off in the meantime
        lock_class(cursor, class_id, exclusive=True)
        settings = read_settings(cursor, "FOR SHARE")
        _check_allowed(settings)
        plan = _plan(cursor, class_id, new)
        if token != plan["token"]:
            raise ApiError("Grades or the scale changed in the meantime. Look at the changes again.", 409, code="preview_changed")
        if plan["old"] == new:
            raise ApiError("This is the scale that the class already has.", 409, code="same_scale")
        cursor.execute(
            "UPDATE classes SET grading_scale = %s, has_custom_scale = %s WHERE id = %s",
            (new, new != settings["grading_scale"], class_id)
        )
        saved = read_grades(cursor, class_id)
        if any(saved[student_id].grade.final_grade != grade for student_id, grade in plan["new_grades"].items()):
            raise RuntimeError("The saved scale gives other grades than the preview.")
        add_to_log(cursor, "change_class_scale", get_class_label(cursor, class_id), {"grading_scale": [as_text(plan["old"]), as_text(new)]})
    return len(plan["changes"])
