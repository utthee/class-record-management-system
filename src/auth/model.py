from google.oauth2 import id_token
from google.auth.transport import requests as grequests
from ..database import db_cursor
from config import CLIENT_ID

# Clocks are never exactly the same. Without this, Google's tokens are refused when the clock of
# this computer is only a second slow. Expired tokens are still refused right after it.
CLOCK_DIFFERENCE = 10  # seconds


def verify_google_token(token: str):
    """Verify Google ID token and return decoded info."""
    try:
        return id_token.verify_oauth2_token(token, grequests.Request(), CLIENT_ID, clock_skew_in_seconds=CLOCK_DIFFERENCE)
    except ValueError:
        raise ValueError("Invalid Google token")


def sign_in_user(email: str, name: str, picture: str) -> dict:
    """
    Find the user of a Google account. A new account waits until an admin approves
    it, and a declined account stays declined.
    """
    with db_cursor(as_dict=True) as cursor:
        cursor.execute(
            "INSERT INTO users (email, name, picture, status) VALUES (lower(%s), %s, %s, 'waiting') ON CONFLICT (lower(email)) DO NOTHING",
            (email, name, picture)
        )
        # An account that was added by an admin gets its name at the first login. Later logins change nothing
        cursor.execute(
            "UPDATE users SET name = COALESCE(name, %s), picture = COALESCE(picture, %s) WHERE lower(email) = lower(%s) AND (name IS NULL OR picture IS NULL)",
            (name, picture, email)
        )
        cursor.execute(
            "SELECT u.id, email, u.name, picture, role, status, faculty_id, d.name AS department "
            "FROM users u LEFT JOIN departments d ON d.id = u.department_id WHERE lower(email) = lower(%s)",
            (email,)
        )
        return cursor.fetchone()
