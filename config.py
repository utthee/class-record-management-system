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
# Only these Google accounts can log in. Separate the emails with commas.
TEACHER_EMAILS = {
    email.strip().lower() for email in os.getenv("TEACHER_EMAILS", "").split(",") if email.strip()
}
if not TEACHER_EMAILS:
    warnings.warn("TEACHER_EMAILS is not set in .env. Nobody will be able to log in.")
CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET", "LMAOSECRET")
RESEND_API_KEY = os.getenv("RESEND_API_KEY")
EMAIL_BATCH_SIZE = os.getenv("EMAIL_BATCH_SIZE")
RESEND_FROM_EMAIL = os.getenv("RESEND_FROM_EMAIL")
# While this is on, every email goes to Resend's test inbox instead of the student.
EMAIL_TEST_MODE = _get_bool("EMAIL_TEST_MODE", "true")
