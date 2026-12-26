"""
Commands for the person who maintains the system. They only run in a terminal on
the computer that hosts the app. There is no route for them, so teachers can't
use them from the browser.
"""
import getpass

import click
from flask.cli import with_appcontext
from psycopg2.errors import StringDataRightTruncation
from psycopg2.extras import Json

from ..database import db_cursor
from ..utils.errors import ApiError
from .model import STUDENT_FIELDS, clean_details, get_student_by_id, update_details


@click.command("correct-student")
@click.argument("student_id")
@click.option("--by", "changed_by", required=True, help="Your name, for the change log.")
@click.option("--new-id", "new_student_id", help="New student ID.")
@click.option("--first-name")
@click.option("--last-name")
@click.option("--year-level")
@click.option("--program", "program_code")
@click.option("--email")
@with_appcontext
def correct_student(student_id, changed_by, new_student_id, **options):
    """Correct the details of a student, even one shared by several teachers."""
    changed_by = changed_by.strip()
    if not changed_by:
        raise click.UsageError("--by cannot be empty.")

    current = get_student_by_id(student_id)
    if current is None:
        raise click.ClickException(f"There is no student with the ID {student_id}.")

    typed = {field: value for field, value in {"student_id": new_student_id, **options}.items() if value is not None}
    try:
        details = clean_details({**current, **typed})
    except ApiError as e:
        raise click.ClickException(e.message)
    changes = {field: [current[field], details[field]] for field in typed if current[field] != details[field]}
    if not changes:
        click.echo("Nothing to change.")
        return

    click.echo(f"{current['first_name']} {current['last_name']} ({student_id})")
    for field, (old, new) in changes.items():
        click.echo(f"  {STUDENT_FIELDS[field]}: {old} -> {new}")
    click.confirm("This changes the student in every class. Continue?", abort=True)

    try:
        with db_cursor(as_dict=True) as cursor:
            cursor.execute("SELECT * FROM students WHERE student_id = %s FOR UPDATE", (student_id,))
            if cursor.fetchone() != current:
                raise ApiError("This student was changed by someone else just now. Run the command again.")
            update_details(cursor, student_id, {**current, **{field: new for field, (_, new) in changes.items()}})
            cursor.execute(
                "INSERT INTO student_change_log (changed_by, computer_user, student_id, changes) VALUES (%s, %s, %s, %s)",
                (changed_by, getpass.getuser(), student_id, Json(changes))
            )
    except ApiError as e:
        raise click.ClickException(e.message)
    except StringDataRightTruncation:
        raise click.ClickException("One of the values is too long.")
    click.echo("Saved and added to student_change_log.")
