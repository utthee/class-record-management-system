"""
Commands for the person who maintains the system. They only run in a terminal on
the computer that hosts the app. There is no route for them, so teachers can't
use them from the browser.
"""
import click

from config import SCHOOL_EMAIL_DOMAIN
from ..admin.model import is_school_email
from ..database import db_cursor
from ..utils.change_log import find_changes
from ..utils.errors import ApiError
from ..utils.maintainer import by_option, maintainer_command
from .model import STUDENT_FIELDS, clean_details, correct_details, get_student_by_id


@click.command("correct-student")
@click.argument("student_id")
@by_option
@click.option("--new-id", "new_student_id", help="New student ID.")
@click.option("--first-name")
@click.option("--last-name")
@click.option("--year-level")
@click.option("--program", "program_code")
@click.option("--email")
@maintainer_command
def correct_student(student_id, changed_by, new_student_id, **options):
    """Correct the details of a student, even one shared by several teachers."""
    current = get_student_by_id(student_id)
    if current is None:
        raise ApiError(f"There is no student with the ID {student_id}.")

    typed = {field: value for field, value in {"student_id": new_student_id, **options}.items() if value is not None}
    details = clean_details({**current, **typed})
    changes = find_changes(current, details, typed)
    if not changes:
        click.echo("Nothing to change.")
        return

    click.echo(f"{current['first_name']} {current['last_name']} ({student_id})")
    for field, (old, new) in changes.items():
        click.echo(f"  {STUDENT_FIELDS[field]}: {old} -> {new}")
    if "email" in changes and not is_school_email(details["email"]):
        click.echo(f"Warning: {details['email']} is not a school email (@{SCHOOL_EMAIL_DOMAIN}).")
    click.confirm("This changes the student in every class. Continue?", abort=True)

    with db_cursor(as_dict=True) as cursor:
        correct_details(cursor, current, {**current, **{field: new for field, (_, new) in changes.items()}}, changed_by)
    click.echo("Saved and added to the change log.")
