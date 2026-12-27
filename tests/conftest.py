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
CS101, CS102 = 1, 2  # classes of TEACHER, both in section CS3. CS101 has Ana and one learning outcome
ANA, BEN = 1, 2  # students 2099-0001 and 2099-0002
BSCS = 1  # their program. It has no name yet


def url(class_id, path=""):
    return f"/api/classes/{class_id}{'/' if path else ''}{path}"


@pytest.fixture(scope="session")
def app():
    return start_server()


@pytest.fixture(autouse=True)
def clean_database():
    db = psycopg2.connect(
        host=config.HOST, user=config.USER, password=config.PASSWORD, database=TEST_DATABASE
    )
    with db, db.cursor() as cursor:
        cursor.execute("DROP SCHEMA IF EXISTS replaced CASCADE; DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        cursor.execute(SCHEMA)
        cursor.execute("SET search_path TO public")  # schema.sql clears it
        cursor.execute("""
            INSERT INTO terms (academic_year, semester) VALUES ('2026-2027', 1), ('2026-2027', 2);
            INSERT INTO users (email, name, role, status) VALUES
                ('teacher@g.msuiit.edu.ph', 'Tess Teacher', 'teacher', 'active'),
                ('other@g.msuiit.edu.ph', 'Otto Other', 'teacher', 'active'),
                ('admin@g.msuiit.edu.ph', 'Ada Admin', 'admin', 'active'),
                ('inactive@g.msuiit.edu.ph', 'Ina Inactive', 'teacher', 'inactive'),
                ('waiting@g.msuiit.edu.ph', 'Will Waiting', 'teacher', 'waiting');
            INSERT INTO programs (code) VALUES ('BSCS');
            INSERT INTO students (student_number, first_name, last_name, year_level, program_id, email) VALUES
                ('2099-0001', 'Ana', 'Aquino', 3, 1, 'ana@example.com'),
                ('2099-0002', 'Ben', 'Bautista', 3, 1, 'ben@example.com');
            INSERT INTO courses (code, name) VALUES ('CS101', 'Programming'), ('CS102', 'Data Structures');
            INSERT INTO classes (course_id, term_id, section_code, teacher_id) VALUES (1, 1, 'CS3', 1), (2, 1, 'CS3', 1);
            INSERT INTO learning_outcomes (class_id, number, description) VALUES (1, 1, 'Write programs');
            INSERT INTO enrollments (class_id, student_id) VALUES (1, 1);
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
        "title": title, "date_given": "2026-10-01", "description": "First half",
        "max_score": 50, "type": "Exam", "weight": 0.3,
        "learning_outcome_ids": [1], **changes,
    }


SCALE = [98, 92, 86, 80, 74, 68, 62, 56, 50]  # the original grading scale


def enroll(class_id, *student_ids):
    for student_id in student_ids:
        execute_query("INSERT INTO enrollments (class_id, student_id) VALUES (%s, %s)", (class_id, student_id))


def add_student(number, program_id=BSCS, first_name="X", last_name="Y"):
    """Student 2099-0003 for 3, and so on. In a new database, the ID is the same number."""
    execute_query(
        "INSERT INTO students (student_number, first_name, last_name, year_level, program_id, email) VALUES (%s, %s, %s, 1, %s, %s)",
        (f"2099-{number:04}", first_name, last_name, program_id, f"{number}@example.com")
    )


def score_ids(class_id, title, student_id=ANA) -> dict:
    """What the browser sends to name one score."""
    enrollment = one("SELECT id FROM enrollments WHERE class_id = %s AND student_id = %s", (class_id, student_id))
    saved = one("SELECT id FROM assessments WHERE class_id = %s AND title = %s", (class_id, title))
    return {"enrollment_id": enrollment and enrollment[0], "assessment_id": saved and saved[0]}


def save_score(client, class_id, title, score, student_id=ANA, **extra):
    return client.put(url(class_id, "scores"), json={**score_ids(class_id, title, student_id), "score": score, **extra})


def class_form(**changes):
    """The New class form with a course that exists."""
    return {
        "course_id": 1, "section_code": "CS4", "academic_year": "2026-2027", "semester": "1st Semester",
        "learning_outcomes": ["One", "Two"], **changes,
    }


def rows(query, params=()):
    return execute_query(query, params, FetchMode.ALL)


def one(query, params=()):
    return execute_query(query, params, FetchMode.ONE)
