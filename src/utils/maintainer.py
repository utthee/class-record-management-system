"""Shared by the commands of the person who maintains the system."""
from functools import wraps

import click
import psycopg2
from flask.cli import with_appcontext
from psycopg2.errors import StringDataRightTruncation

from .errors import ApiError


def maintainer_command(command):
    """
    Run a command with the app. If it fails, show a short error in the terminal and
    end with an error code. Failed commands are not added to the change log.
    """
    @with_appcontext
    @wraps(command)
    def run(*args, **kwargs):
        try:
            return command(*args, **kwargs)
        except ApiError as e:
            reason = e.message
        except StringDataRightTruncation:
            reason = "One of the values is too long."
        except psycopg2.Error as e:
            reason = f"Database error: {str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__}."
        raise click.ClickException(f"{reason} Nothing was changed.")
    return run


def read_name(context, parameter, value: str) -> str:
    """Every command needs to know who runs it, for the change log."""
    if not value.strip():
        raise click.UsageError("--by cannot be empty.")
    return value.strip()


by_option = click.option("--by", "changed_by", required=True, callback=read_name, help="Your name, for the change log.")
