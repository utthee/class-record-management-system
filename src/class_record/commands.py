import click

from config import DATABASE
from ..database import db_cursor
from ..utils.class_grades import all_sections, is_outdated, lock_section, read_grades, recalculate, stored_grades
from ..utils.maintainer import maintainer_command


@click.command("recalculate-grades")
@maintainer_command
def recalculate_grades():
    """Update stored percentages that do not match the saved scores."""
    click.echo(f"Database: {DATABASE}")
    total = 0
    with db_cursor() as cursor:
        sections = all_sections(cursor)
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
