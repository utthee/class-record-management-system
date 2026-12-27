"""
Commands for the person who maintains the system. They only run in a terminal on
the computer that hosts the app. There is no route for them.
"""
import os

import click

from config import DATABASE
from ..database import db_cursor
from ..utils.maintainer import by_option, maintainer_command
from .accounts import USERS, add_user, is_school_email, update_user


def _find_users(cursor, emails) -> dict[str, dict]:
    cursor.execute(f"{USERS} WHERE lower(email) = ANY(%s) ORDER BY id FOR UPDATE", (list(emails),))
    return {user["email"].lower(): user for user in cursor.fetchall()}


@click.command("import-teachers")
@by_option
@maintainer_command
def import_teachers(changed_by):
    """Approve the teachers listed in TEACHER_EMAILS in .env."""
    listed = dict.fromkeys(e.strip().lower() for e in os.getenv("TEACHER_EMAILS", "").split(",") if e.strip())
    emails = [email for email in listed if is_school_email(email)]
    click.echo(f"Database: {DATABASE}")

    with db_cursor(as_dict=True) as cursor:
        users = _find_users(cursor, emails)
        approve = [email for email in emails if email not in users or users[email]["status"] == "waiting"]
        cursor.execute(
            "SELECT email, (SELECT count(*) FROM classes WHERE teacher_id = users.id AND deleted_at IS NULL) AS classes "
            "FROM users WHERE status = 'waiting' AND NOT lower(email) = ANY(%s) ORDER BY email",
            (emails,)
        )
        others = cursor.fetchall()

    def show(title, lines):
        if lines:
            click.echo(f"\n{title}")
            for line in lines:
                click.echo(f"  {line}")

    show("Will be approved:", approve)
    show("Already approved:", [e for e in emails if e in users and users[e]["status"] == "active"])
    show("Not changed, because an admin closed these accounts:", [
        f"{e} ({users[e]['status']})" for e in emails if e in users and users[e]["status"] in ("declined", "inactive")
    ])
    show("Skipped, because these are not school emails:", [e for e in listed if e not in emails])
    show("Not in the list, so they keep waiting for an admin:", [
        f"{user['email']} ({user['classes']} {'class' if user['classes'] == 1 else 'classes'})" for user in others
    ])
    if not approve:
        click.echo("\nNobody to approve.")
        return

    click.confirm(f"\nApprove {len(approve)} {'teacher' if len(approve) == 1 else 'teachers'}?", abort=True)
    with db_cursor(as_dict=True) as cursor:
        users = _find_users(cursor, approve)
        for email in approve:
            user = users.get(email) or add_user(cursor, email)
            if user["status"] == "waiting":
                update_user(cursor, user, "approve", {"status": "active"}, changed_by)
    click.echo("Saved and added to the change log.")


@click.command("make-admin")
@click.argument("email")
@by_option
@maintainer_command
def make_admin(email, changed_by):
    """Make someone an active admin. Use this for the first admin, or if no admin can sign in."""
    email = email.strip().lower()
    click.echo(f"Database: {DATABASE}")
    with db_cursor(as_dict=True) as cursor:
        user = _find_users(cursor, [email]).get(email)
        if user is None:
            user = add_user(cursor, email)
            click.echo(f"{email} has not signed in yet. The account will be created.")
        elif user["role"] == "admin" and user["status"] == "active":
            click.echo(f"{email} is already an active admin.")
            return
        else:
            click.echo(f"{email} is now: {user['role']}, {user['status']}.")
        click.confirm(f"Make {email} an active admin?", abort=True)
        update_user(cursor, user, "make_admin", {"role": "admin", "status": "active"}, changed_by)
    click.echo("Saved and added to the change log.")
