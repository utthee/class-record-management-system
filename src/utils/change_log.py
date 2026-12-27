"""
The history of admin actions and maintainer commands. Entries can only be added.
The database refuses to edit or delete them.
"""
import getpass

from flask import g, has_request_context
from psycopg2.extras import Json

# Only these fields may be logged, so a password, token or score can never get in
LOGGED_FIELDS = {
    # users
    "role", "status", "faculty_id", "department",
    # students
    "student_number", "first_name", "last_name", "year_level", "program_code", "email", "review", "student_numbers", "classes",
    # programs and their outcomes
    "program_name", "outcomes",
    # colleges, departments and courses
    "college", "college_name", "department_name", "course_code", "course_name", "is_ge", "program", "course_type", "curriculum_year",
    "learning_outcomes", "class_names", "program_double", "outcome_code", "description", "is_active", "order",
    # the catalog of the school, only as numbers of records
    "catalog_added", "catalog_changed", "catalog_approved",
    # classes
    "class_status", "grading_scale", "can_customize_scale", "categories", "category", "is_counted",
    "late_value", "absence_limit", "attendance_weight",
    # school years
    "year_status",
}


def find_changes(old, new, fields) -> dict[str, list]:
    """Return {field: [old value, new value]} for the fields that are different."""
    return {field: [old[field], new[field]] for field in fields if old[field] != new[field]}


def add_to_log(cursor, action: str, target: str, changes: dict[str, list], changed_by: str | None = None):
    """
    Add an entry in the same transaction as the change itself, so both are saved or
    neither is. A request uses the signed-in user. A command must pass `changed_by`.
    """
    unexpected = set(changes) - LOGGED_FIELDS
    if unexpected:
        raise ValueError(f"These fields must not be logged: {', '.join(sorted(unexpected))}")

    if has_request_context():
        changed_by, user_id, computer_user = g.user["email"], g.user["id"], None
    else:
        user_id, computer_user = None, getpass.getuser()
    cursor.execute(
        "INSERT INTO change_log (changed_by, user_id, computer_user, action, target, changes) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (changed_by, user_id, computer_user, action, target, Json(changes))
    )
