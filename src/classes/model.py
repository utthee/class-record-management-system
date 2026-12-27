from psycopg2.errors import UniqueViolation

from ..database import FetchMode, db_cursor, execute_query
from ..utils.categories import add_suggested
from ..utils.class_grades import fetch_dicts, get_class_info, get_class_label, lock_class
from ..utils.errors import ApiError
from ..utils.general import CLASS_FIELDS, CLASSES, SEMESTERS, class_label, with_semester_name
from ..utils.grading_scale import describe_scale
from .courses import copy_default_links, read_course


def get_classes(user_id: int) -> list[dict]:
    rows = execute_query(
        f"""
            SELECT {CLASS_FIELDS},
                   (SELECT count(*) FROM enrollments e WHERE e.class_id = cl.id) AS student_count,
                   NOT EXISTS (SELECT 1 FROM learning_outcomes lo WHERE lo.class_id = cl.id) AS needs_setup,
                   (
                       SELECT count(*) FROM assessments a JOIN scores s ON s.assessment_id = a.id
                       WHERE a.class_id = cl.id AND s.score > a.max_score
                   ) AS high_score_count,
                   has_custom_scale AND grading_scale <> (SELECT grading_scale FROM school_settings) AS has_custom_scale
            FROM {CLASSES}
            WHERE cl.teacher_id = %s AND cl.deleted_at IS NULL
        """,
        (user_id,), FetchMode.ALL, as_dict=True
    )
    return [with_semester_name(row) for row in rows]


def find_class(user_id: int, academic_year, semester: int, section_code, course_code) -> int:
    """The ID of a class of this teacher, for links from before classes had an ID."""
    found = execute_query(
        f"SELECT cl.id FROM {CLASSES} WHERE cl.teacher_id = %s AND cl.deleted_at IS NULL "
        "AND t.academic_year = %s AND t.semester = %s AND cl.section_code = %s AND upper(c.code) = upper(%s)",
        (user_id, academic_year, semester, section_code, course_code), FetchMode.ONE
    )
    if found is None:
        raise ApiError("Class not found.", 404)
    return found[0]


def get_class(class_id: int) -> dict:
    with db_cursor() as cursor:
        info = get_class_info(cursor, class_id)
        [target] = fetch_dicts(cursor, "SELECT outcome_target FROM classes WHERE id = %s", (class_id,))
        outcomes = fetch_dicts(cursor, "SELECT id, description, target FROM learning_outcomes WHERE class_id = %s ORDER BY number", (class_id,))
        scale = describe_scale(cursor, class_id)
    return {
        **with_semester_name(info), **target,
        "grading_scale": scale,
        "learning_outcomes": outcomes,  # without a target of its own, one uses the target of the class
    }


def change_categories(class_id: int, change, data: dict):
    """change is save_categories or merge_categories."""
    with db_cursor() as cursor:
        lock_class(cursor, class_id, exclusive=True)
        change(cursor, class_id, data)


# ---- Learning outcomes

def read_learning_outcomes(values) -> list[str]:
    """Check the learning outcomes of a class form. An empty list must be handled by the caller."""
    if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
        raise ApiError("The learning outcomes are not in the right format.")
    cleaned = [value.strip() for value in values]
    if any(not value for value in cleaned) and any(cleaned):
        raise ApiError("Describe every learning outcome, or remove the empty ones.")
    return [value for value in cleaned if value]


def _save_learning_outcomes(cursor, class_id: int, learning_outcomes: list[str]):
    """Number the learning outcomes from 1 and save them. Existing ones are updated, so they keep their ID and links."""
    cursor.executemany(
        "INSERT INTO learning_outcomes (class_id, number, description) VALUES (%s, %s, %s) "
        "ON CONFLICT (class_id, number) DO UPDATE SET description = EXCLUDED.description",
        [(class_id, number, description) for number, description in enumerate(learning_outcomes, start=1)]
    )


def _count_learning_outcomes(cursor, class_id: int) -> int:
    cursor.execute("SELECT count(*) FROM learning_outcomes WHERE class_id = %s", (class_id,))
    return cursor.fetchone()[0]


def delete_learning_outcome(class_id: int, learning_outcome_id: int):
    """Delete a learning outcome that no assessment uses, and number the later ones again."""
    with db_cursor() as cursor:
        # Two people can't both delete one of the last two, because the second one waits here
        lock_class(cursor, class_id, exclusive=True)
        cursor.execute("SELECT number FROM learning_outcomes WHERE id = %s AND class_id = %s", (learning_outcome_id, class_id))
        found = cursor.fetchone()
        if found is None:
            raise ApiError("This learning outcome was not found. Refresh the page and try again.", 404)
        number = found[0]
        if _count_learning_outcomes(cursor, class_id) == 1:
            raise ApiError("This is the last learning outcome. A class needs at least one, so add another one first.", 409)

        cursor.execute("SELECT count(*) FROM assessment_learning_outcomes WHERE learning_outcome_id = %s", (learning_outcome_id,))
        used = cursor.fetchone()[0]
        if used:
            assessments = "1 assessment" if used == 1 else f"{used} assessments"
            raise ApiError(f"LO{number} is used by {assessments}. Link {'it' if used == 1 else 'them'} to another learning outcome first.", 409)

        cursor.execute("DELETE FROM learning_outcomes WHERE id = %s", (learning_outcome_id,))
        cursor.execute("SELECT id FROM learning_outcomes WHERE class_id = %s AND number > %s ORDER BY number", (class_id, number))
        # One at a time and in order, so no two have the same number
        for (later,) in cursor.fetchall():
            cursor.execute("UPDATE learning_outcomes SET number = number - 1 WHERE id = %s", (later,))


# ---- Adding, editing and duplicating

def _read_term(cursor, academic_year, semester: int) -> dict:
    """A class can only be in a school year and term that an admin has opened."""
    # The lock keeps an admin from removing the school year before the class is saved
    found = fetch_dicts(
        cursor, "SELECT id, academic_year, semester FROM terms WHERE academic_year = %s AND semester = %s FOR KEY SHARE", (academic_year, semester)
    )
    if not found:
        raise ApiError(
            f"{SEMESTERS[semester]} of {academic_year} is not open yet. Ask an administrator to add the school year.", 409, code="term_closed"
        )
    return found[0]


def _already_exists(user_id: int, course: dict, term: dict, section_code: str) -> ApiError:
    """The error for a class with the same course, term and section. An own deleted one can be restored instead."""
    label = class_label({"course_code": course["code"], "section_code": section_code, **term})
    own_deleted = execute_query(
        "SELECT id FROM classes WHERE course_id = %s AND term_id = %s AND section_code = %s AND teacher_id = %s AND deleted_at IS NOT NULL",
        (course["id"], term["id"], section_code, user_id), FetchMode.ONE
    )
    if own_deleted:
        return ApiError(
            f"{label} is in your deleted classes. Restore it, or change the section or the term.", 409, code="deleted_class",
            data={"class": {**with_semester_name(term), "id": own_deleted[0], "course_code": course["code"], "section_code": section_code}}
        )
    return ApiError(f"{label} already exists.", 409, code="class_exists")


def add_class(user_id: int, data: dict, section_code: str, semester: int, learning_outcomes: list[str]) -> int:
    if not learning_outcomes:
        raise ApiError("A class needs at least one learning outcome.")
    course = term = None
    try:
        with db_cursor() as cursor:
            term = _read_term(cursor, data.get("academic_year"), semester)
            course, custom_name = read_course(cursor, data, user_id)
            cursor.execute(
                "INSERT INTO classes (course_id, term_id, section_code, teacher_id, custom_name, grading_scale) "
                "SELECT %s, %s, %s, %s, %s, grading_scale FROM school_settings RETURNING id",
                (course["id"], term["id"], section_code, user_id, custom_name)
            )
            class_id = cursor.fetchone()[0]
            _save_learning_outcomes(cursor, class_id, learning_outcomes)
            copy_default_links(cursor, class_id, course["id"])
            add_suggested(cursor, class_id)
            return class_id
    except UniqueViolation:
        raise _already_exists(user_id, course, term, section_code)


def edit_class(user_id: int, class_id: int, data: dict, section_code: str, semester: int, learning_outcomes: list[str]):
    """saved_outcomes in data are the learning outcomes that the form started with."""
    course = term = None
    try:
        with db_cursor() as cursor:
            lock_class(cursor, class_id, exclusive=True)
            # They are saved by position. If one was deleted in the meantime, the others would get wrong names
            if data.get("saved_outcomes") is not None:
                cursor.execute("SELECT description FROM learning_outcomes WHERE class_id = %s ORDER BY number", (class_id,))
                if [row[0] for row in cursor.fetchall()] != data["saved_outcomes"]:
                    raise ApiError("The learning outcomes were changed somewhere else. Refresh the page and try again.", 409)
            # A class from before this rule can still be renamed while it needs setup
            if not learning_outcomes and _count_learning_outcomes(cursor, class_id) > 0:
                raise ApiError("A class needs at least one learning outcome.")
            term = _read_term(cursor, data.get("academic_year"), semester)
            course, custom_name = read_course(cursor, data, user_id)
            cursor.execute(
                "UPDATE classes SET course_id = %s, term_id = %s, section_code = %s, custom_name = %s WHERE id = %s",
                (course["id"], term["id"], section_code, custom_name, class_id)
            )
            _save_learning_outcomes(cursor, class_id, learning_outcomes)
    except UniqueViolation:
        raise _already_exists(user_id, course, term, section_code)


def duplicate_class(user_id: int, class_id: int, section_code: str, academic_year, semester: int, include_assessments: bool) -> tuple[int, str]:
    """Returns the ID of the copy and a message. Students and scores are not copied."""
    course = term = None
    try:
        with db_cursor() as cursor:
            # The learning outcomes must not be deleted while they are copied
            lock_class(cursor, class_id)
            if _count_learning_outcomes(cursor, class_id) == 0:
                raise ApiError("Add a learning outcome to this class first. Every new class needs at least one.", 409)
            [course] = fetch_dicts(cursor, "SELECT c.id, c.code FROM courses c JOIN classes cl ON cl.course_id = c.id WHERE cl.id = %s", (class_id,))
            term = _read_term(cursor, academic_year, semester)
            # Without custom scales, the copy starts with the school default like every new class
            cursor.execute(
                "INSERT INTO classes (course_id, term_id, section_code, teacher_id, custom_name, outcome_target, grading_scale, has_custom_scale) "
                "SELECT cl.course_id, %s, %s, %s, cl.custom_name, cl.outcome_target, "
                "CASE WHEN can_customize_scale THEN cl.grading_scale ELSE s.grading_scale END, can_customize_scale AND cl.has_custom_scale "
                "FROM classes cl, school_settings s WHERE cl.id = %s RETURNING id",
                (term["id"], section_code, user_id, class_id)
            )
            new_id = cursor.fetchone()[0]
            cursor.execute(
                "INSERT INTO learning_outcomes (class_id, number, description, target) "
                "SELECT %s, number, description, target FROM learning_outcomes WHERE class_id = %s",
                (new_id, class_id)
            )
            cursor.execute(
                "INSERT INTO learning_outcome_links (learning_outcome_id, outcome_id) "
                "SELECT new.id, l.outcome_id FROM learning_outcomes old JOIN learning_outcome_links l ON l.learning_outcome_id = old.id "
                "JOIN learning_outcomes new ON new.class_id = %s AND new.number = old.number WHERE old.class_id = %s",
                (new_id, class_id)
            )
            cursor.execute(
                "INSERT INTO grade_categories (class_id, name, weight, counting, display_order) "
                "SELECT %s, name, weight, counting, display_order FROM grade_categories WHERE class_id = %s ORDER BY display_order, id",
                (new_id, class_id)
            )
            if include_assessments:
                cursor.execute(
                    "INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id, is_counted) "
                    "SELECT %s, title, description, type, date_given, max_score, new.id, is_counted FROM assessments a "
                    "JOIN grade_categories old ON old.id = a.category_id JOIN grade_categories new ON new.class_id = %s AND new.name = old.name "
                    "WHERE a.class_id = %s ORDER BY a.id",
                    (new_id, new_id, class_id)
                )
                cursor.execute(
                    "INSERT INTO assessment_learning_outcomes (assessment_id, learning_outcome_id, class_id) "
                    "SELECT new_a.id, new_lo.id, new_a.class_id FROM assessment_learning_outcomes l "
                    "JOIN assessments old_a ON old_a.id = l.assessment_id JOIN learning_outcomes old_lo ON old_lo.id = l.learning_outcome_id "
                    "JOIN assessments new_a ON new_a.class_id = %s AND new_a.title = old_a.title "
                    "JOIN learning_outcomes new_lo ON new_lo.class_id = new_a.class_id AND new_lo.number = old_lo.number WHERE l.class_id = %s",
                    (new_id, class_id)
                )
            return new_id, f"{get_class_label(cursor, new_id)} was copied from {get_class_label(cursor, class_id)}."
    except UniqueViolation:
        raise _already_exists(user_id, course, term, section_code)
