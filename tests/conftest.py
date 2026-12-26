"""
The tests run on a separate PostgreSQL database that is wiped every time.
Create it once with: createdb -U postgres mcs_test
"""
import os
from pathlib import Path

import pytest

TEST_DATABASE = os.getenv("TEST_DATABASE", "mcs_test")
if not TEST_DATABASE.endswith("_test"):
    raise RuntimeError("TEST_DATABASE must end in _test, because the tests delete everything in it.")

# Set these before the app loads config.py, so the tests never use the real
# database or send real emails.
os.environ["DATABASE"] = TEST_DATABASE
os.environ["SECRET_KEY"] = "only-for-tests-0123456789-0123456789"
os.environ["CLIENT_ID"] = "test-client-id"
os.environ["RESEND_API_KEY"] = "test"
os.environ["RESEND_FROM_EMAIL"] = "test@example.com"
os.environ["EMAIL_TEST_MODE"] = "true"

import psycopg2

import config
from src import start_server
from src.database import execute_query, FetchMode
from src.utils.sessions import start_session

SCHEMA = (Path(__file__).parent.parent / "database" / "schema.sql").read_text(encoding="utf-8")
TEACHER, OTHER_TEACHER, ADMIN, INACTIVE, WAITING = 1, 2, 3, 4, 5
CS101 = {"section_code": "CS3", "subject_code": "CS101", "academic_year": "2026-2027", "semester": "1st Semester"}
CS102 = {**CS101, "subject_code": "CS102"}


@pytest.fixture(scope="session")
def app():
    return start_server()


@pytest.fixture(autouse=True)
def clean_database():
    db = psycopg2.connect(
        host=config.HOST, user=config.USER, password=config.PASSWORD, database=TEST_DATABASE
    )
    with db, db.cursor() as cursor:
        cursor.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        cursor.execute(SCHEMA)
        cursor.execute("SET search_path TO public")  # schema.sql clears it
        cursor.execute("""
            INSERT INTO offering_schedule VALUES ('2026-2027', 1), ('2026-2027', 2);
            INSERT INTO users (email, name, role, status) VALUES
                ('teacher@g.msuiit.edu.ph', 'Tess Teacher', 'teacher', 'active'),
                ('other@g.msuiit.edu.ph', 'Otto Other', 'teacher', 'active'),
                ('admin@g.msuiit.edu.ph', 'Ada Admin', 'admin', 'active'),
                ('inactive@g.msuiit.edu.ph', 'Ina Inactive', 'teacher', 'inactive'),
                ('waiting@g.msuiit.edu.ph', 'Will Waiting', 'teacher', 'waiting');
            INSERT INTO students VALUES
                ('2099-0001', 'Ana', 'Aquino', 3, 'BSCS', 'ana@example.com'),
                ('2099-0002', 'Ben', 'Bautista', 3, 'BSCS', 'ben@example.com');
            INSERT INTO section VALUES
                ('CS3', 'CS101', 'Programming', '2026-2027', 1, 1),
                ('CS3', 'CS102', 'Data Structures', '2026-2027', 1, 1);
            INSERT INTO learning_outcome VALUES (1, 'CS3', '2026-2027', 1, 'Write programs', 'CS101');
            INSERT INTO enrolls VALUES ('2099-0001', 'CS3', 'CS101', '2026-2027', 1, 0);
        """)
    db.close()


@pytest.fixture(autouse=True)
def no_real_emails(monkeypatch):
    def blocked(*args):
        raise AssertionError("A test tried to send a real email.")

    monkeypatch.setattr("resend.Emails.send", blocked)
    monkeypatch.setattr("resend.Batch.send", blocked)


@pytest.fixture
def anonymous(app):
    return app.test_client()


@pytest.fixture
def teacher(app):
    return _logged_in(app, TEACHER)


@pytest.fixture
def other_teacher(app):
    return _logged_in(app, OTHER_TEACHER)


@pytest.fixture
def admin(app):
    return _logged_in(app, ADMIN)


@pytest.fixture
def inactive(app):
    return _logged_in(app, INACTIVE)


@pytest.fixture
def waiting(app):
    return _logged_in(app, WAITING)


def _logged_in(app, user_id):
    client = app.test_client()
    client.set_cookie("auth_token", start_session(user_id))
    return client


def assessment(title="Midterm Exam", **changes):
    return {
        **CS101, "title": title, "date_held": "2026-10-01", "description": "First half",
        "max_score": 50, "type": "Exam", "weight": 0.3,
        "selectedOutcomes": [1], **changes,
    }


SCALE = [98, 92, 86, 80, 74, 68, 62, 56, 50]  # the original grading scale


def one(query, params=()):
    return execute_query(query, params, FetchMode.ONE)
