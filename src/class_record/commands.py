import click
from flask.cli import with_appcontext

from ..database import FetchMode, db_cursor, execute_query
from ..utils.class_grades import IN_SECTION, lock_section, read_grades, recalculate


def all_sections() -> list[tuple]:
    return execute_query(
        "SELECT section_code, subject_code, academic_year, semester FROM section "
        "ORDER BY academic_year DESC, semester DESC, subject_code, section_code",
        fetch=FetchMode.ALL
    )


def stored_grades(cursor, section) -> dict[str, float | None]:
    cursor.execute(f"SELECT student_id, grade FROM enrolls WHERE {IN_SECTION}", section)
    return dict(cursor.fetchall())


def is_outdated(stored, percentage) -> bool:
    if stored is None or percentage is None:
        return stored is not None or percentage is not None
    return stored != float(percentage)


@click.command("recalculate-grades")
@with_appcontext
def recalculate_grades():
    """Update stored percentages that do not match the saved scores."""
    total = 0
    sections = all_sections()
    with db_cursor() as cursor:
        for section in sections:
            stored = stored_grades(cursor, section)
            grades = read_grades(cursor, section)
            count = sum(is_outdated(stored[student], result.grade.percentage) for student, result in grades.items())
            total += count
            if count:
                section_code, subject_code, academic_year, semester = section
                click.echo(f"{subject_code} {section_code}, {academic_year} semester {semester}: {count} of {len(grades)} students")
    if total == 0:
        click.echo("Every stored percentage already matches the saved scores.")
        return

    click.confirm(f"Update {total} stored percentages? Scores are not changed.", abort=True)
    with db_cursor() as cursor:
        for section in sections:
            lock_section(cursor, section, exclusive=True)
            recalculate(cursor, section)
    click.echo("Saved.")
