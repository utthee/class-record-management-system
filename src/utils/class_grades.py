"""
Applies the grade rules in grades.py to the scores in the database.
In these functions, section is (section_code, subject_code, academic_year, semester).
"""
from typing import NamedTuple

from .errors import ApiError
from .grades import Grade, compute_grade

IN_SECTION = "section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s"


class StudentScores(NamedTuple):
    scores: dict[str, float | None]
    needs_review: list[str]  # titles of old zeros that may be missing scores
    grade: Grade


def lock_section(cursor, section, exclusive: bool = False):
    """
    Lock a class until the transaction ends. Saving scores shares the lock, so many
    can be saved at once. Changing assessments needs the class for itself.
    """
    cursor.execute(
        # If the class is deleted while this waits, it is not found anymore
        f"SELECT 1 AS found FROM section WHERE {IN_SECTION} AND deleted_at IS NULL FOR {'UPDATE' if exclusive else 'SHARE'}",
        section
    )
    if cursor.fetchone() is None:
        raise ApiError("Section not found.", 404)


def lock_student(cursor, section, student_id):
    """Make a second save for the same student wait until the first one is finished."""
    cursor.execute(f"SELECT 1 FROM enrolls WHERE {IN_SECTION} AND student_id = %s FOR UPDATE", (*section, student_id))
    if cursor.fetchone() is None:
        raise ApiError("Student or assessment not found in this section.", 404)


def read_grades(cursor, section, student_id=None) -> dict[str, StudentScores]:
    """Compute the grade of every student in a class, or of one student, with the grading scale of the class."""
    # A plain cursor returns tuples and a dictionary cursor returns dictionaries
    def rows(query, params):
        cursor.execute(query, params)
        names = [column.name for column in cursor.description]
        return [row if isinstance(row, dict) else dict(zip(names, row)) for row in cursor.fetchall()]

    found = rows(f"SELECT grading_scale FROM section WHERE {IN_SECTION}", section)
    if not found:
        return {}
    scale = found[0]["grading_scale"]
    assessments = {
        row["title"]: row
        for row in rows(f"SELECT title, max_score, weight FROM assessment WHERE {IN_SECTION} ORDER BY date_taken, title", section)
    }
    students = {}
    for row in rows(
        "SELECT student_id, title, score, needs_review FROM enrolls "
        "LEFT JOIN takes USING (student_id, section_code, subject_code, academic_year, semester) "
        f"WHERE {IN_SECTION} AND student_id = COALESCE(%s, student_id) ORDER BY title",
        (*section, student_id)
    ):
        scores, needs_review = students.setdefault(row["student_id"], ({}, []))
        if row["title"] is not None:
            scores[row["title"]] = row["score"]
        if row["needs_review"]:
            needs_review.append(row["title"])

    return {
        student: StudentScores(scores, needs_review, compute_grade(scores, assessments, scale))
        for student, (scores, needs_review) in students.items()
    }


def find_high_scores(cursor, section) -> list[dict]:
    """
    Saved scores above the highest score of their assessment. New ones are refused, but the first
    versions of the app did not check this. They still count, so results can be above 100%.
    They are never lowered here, because only the teacher knows the right score.
    """
    cursor.execute(
        "SELECT student_id, title, score, max_score, "
        "ARRAY(SELECT learning_outcome_code FROM assessment_learning_outcome o WHERE (o.title, o.section_code, o.subject_code, "
        "o.academic_year, o.semester) = (a.title, a.section_code, a.subject_code, a.academic_year, a.semester) ORDER BY 1) "
        "FROM assessment a JOIN takes USING (title, section_code, subject_code, academic_year, semester) "
        "JOIN enrolls USING (student_id, section_code, subject_code, academic_year, semester) "
        f"WHERE {IN_SECTION} AND score > max_score ORDER BY date_taken, title, student_id",
        section
    )
    names = ("student_id", "title", "score", "max_score", "learning_outcomes")
    return [dict(zip(names, row.values() if isinstance(row, dict) else row)) for row in cursor.fetchall()]


def recalculate(cursor, section, student_id=None) -> dict[str, StudentScores]:
    """
    Save the percentage of every student in a class, or of one student. The final grade is never
    stored. It always follows from the percentage and the grading scale of the class.
    """
    grades = read_grades(cursor, section, student_id)
    cursor.executemany(
        f"UPDATE enrolls SET grade = %s WHERE {IN_SECTION} AND student_id = %s",
        [(result.grade.percentage, *section, student) for student, result in grades.items()]
    )
    return grades


def describe(result: StudentScores) -> dict:
    """The grade as it is sent to the browser. Percentages are text, so 80.00 keeps its zeros."""
    percentage, final_grade, missing = result.grade
    return {
        "percentage": None if percentage is None else str(percentage),
        "final_grade": None if final_grade is None else str(final_grade),
        "missing": list(missing),
        "needs_review": result.needs_review,
    }


# ---- For the commands

def all_sections(cursor) -> list[tuple]:
    """Without deleted classes. A stored percentage is only a copy, so a restored class needs nothing."""
    cursor.execute(
        "SELECT section_code, subject_code, academic_year, semester FROM section WHERE deleted_at IS NULL "
        "ORDER BY academic_year DESC, semester DESC, subject_code, section_code"
    )
    return cursor.fetchall()


def stored_grades(cursor, section) -> dict[str, float | None]:
    cursor.execute(f"SELECT student_id, grade FROM enrolls WHERE {IN_SECTION}", section)
    return dict(cursor.fetchall())


def is_outdated(stored, percentage) -> bool:
    """Whether a stored percentage does not match the computed one."""
    if stored is None or percentage is None:
        return stored is not None or percentage is not None
    return stored != float(percentage)
