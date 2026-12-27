"""Settings of the whole school, for admins."""
from ..classes.class_fields import CLASS_FIELDS, CLASSES, with_semester_name
from ..database import db_cursor
from ..grades.grading_scale import as_numbers, as_text, find_status, read_scale, read_settings
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from .accounts import lock_admins


def get_grading_scale() -> dict:
    """The school default, the switch, and the classes with another scale. Has no students or scores."""
    with db_cursor(as_dict=True) as cursor:
        settings = read_settings(cursor)
        cursor.execute(
            f"SELECT {CLASS_FIELDS}, cl.grading_scale, cl.has_custom_scale, "
            f"COALESCE(u.name, u.email) AS teacher FROM {CLASSES} JOIN users u ON u.id = cl.teacher_id "
            "WHERE cl.deleted_at IS NULL AND cl.grading_scale <> %s "
            "ORDER BY t.academic_year DESC, t.semester DESC, c.code, cl.section_code",
            (settings["grading_scale"],)
        )
        classes = [
            {
                **{field: row[field] for field in ("id", "section_code", "course_code", "academic_year", "course_name", "teacher")},
                "semester": with_semester_name(row)["semester"],
                "minimums": as_numbers(row["grading_scale"]),
                "status": find_status(row["grading_scale"], row["has_custom_scale"], settings["grading_scale"]),
            }
            for row in cursor.fetchall()
        ]
    return {
        "minimums": as_numbers(settings["grading_scale"]),
        "can_customize": settings["can_customize_scale"],
        "custom_classes": [item for item in classes if item["status"] == "custom"],
        "earlier_count": sum(item["status"] == "earlier" for item in classes),
    }


def change_default_scale(values, saved_values):
    """
    Change the scale that new classes start with. Existing classes have their own copy, so no
    grade changes. saved_values is the default that the admin saw.
    """
    new = read_scale(values)
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        old = read_settings(cursor, "FOR UPDATE")["grading_scale"]
        if saved_values != as_numbers(old):
            raise ApiError("Another administrator changed the school default just now. Refresh the page and look again.", 409)
        if new == old:
            return
        cursor.execute("UPDATE school_settings SET grading_scale = %s", (new,))
        add_to_log(cursor, "change_default_scale", "for new classes", {"grading_scale": [as_text(old), as_text(new)]})


def allow_custom_scales(can_customize):
    """Only decides who can change a scale from now on. It never changes a scale or a grade."""
    if not isinstance(can_customize, bool):
        raise ApiError("Choose on or off.")
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        # Waits for a teacher who is saving a scale right now
        old = read_settings(cursor, "FOR UPDATE")["can_customize_scale"]
        if old == can_customize:
            return
        cursor.execute("UPDATE school_settings SET can_customize_scale = %s", (can_customize,))
        names = {True: "on", False: "off"}
        add_to_log(cursor, "allow_custom_scales", "by teachers", {"can_customize_scale": [names[old], names[can_customize]]})
