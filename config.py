import os
import secrets
import warnings
from dotenv import load_dotenv

load_dotenv()

def _get_bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")

HOST = os.getenv("HOST", "localhost")
USER = os.getenv("DB_USER", "postgres")
PASSWORD = os.getenv("PASSWORD", "trololololololol")
DATABASE = os.getenv("DATABASE", "makeyourowndb")
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    # A key written in the code would let anyone create a valid login.
    SECRET_KEY = secrets.token_hex(32)
    warnings.warn("SECRET_KEY is not set in .env. Everyone will be logged out when the server restarts.")
DEBUG = _get_bool("FLASK_DEBUG", "false")
# Teachers sign in with this kind of Google account. Who may use the app is in the
# users table, see src/utils/access.py. TEACHER_EMAILS in .env is not used for access.
SCHOOL_EMAIL_DOMAIN = "g.msuiit.edu.ph"
CLIENT_ID = os.getenv("CLIENT_ID")
RESEND_API_KEY = os.getenv("RESEND_API_KEY")
RESEND_FROM_EMAIL = os.getenv("RESEND_FROM_EMAIL")
# While this is on, every email goes to Resend's test inbox instead of the student.
EMAIL_TEST_MODE = _get_bool("EMAIL_TEST_MODE", "true")
# Shows msu-iit-logo.png from this folder in the app, print, Excel and emails. See src/school_logo/logo.py
SHOW_SCHOOL_LOGO = _get_bool("SHOW_SCHOOL_LOGO", "false")
