"""
Takes the screenshots of the README again, for when the design changes. See "Take the screenshots again" in
docs/development.md.

Everybody in them is made up. They come from a database of their own, which is emptied first. The script refuses
any database that does not end in _test, so it can never touch the real one. Emails are blocked.
"""
import os
import random
import sys
from datetime import date, timedelta
from pathlib import Path
from threading import Thread

PROJECT = Path(__file__).parent.parent
FOLDER = PROJECT / "docs" / "screenshots"
DATABASE = os.getenv("SCREENSHOTS_DATABASE", "mcs_screenshots_test")
DESKTOP, PHONE = (1440, 900), (390, 844)
SHARPNESS = 2  # pixels per point, so the text is sharp on every screen
LARGEST = 500_000  # bytes per file
VERSION = "v1"  # at the end of every file name, such as home-v1.png. See docs/development.md before you change it

if not DATABASE.endswith("_test"):
    sys.exit("The name of the database must end in _test, because everything in it is deleted.")
# Before the app reads its settings from .env. Only the server and password of the database come from there
os.environ.update(DATABASE=DATABASE, SECRET_KEY="only-for-screenshots-0123456789-0123456789", CLIENT_ID="screenshots",
                  RESEND_API_KEY="blocked", RESEND_FROM_EMAIL="nobody@example.com", EMAIL_TEST_MODE="true",
                  SHOW_SCHOOL_LOGO="false")  # the logo of the school is not in Git, and not in the README
sys.path.insert(0, str(PROJECT))

TEACHER = ("Elena Marquez", "elena.marquez@example.com")
FIRST_NAMES = "Althea Bianca Carlo Daniela Enzo Francine Gabriel Hannah Ivan Jasmine Kenneth Lara Miguel Nicole Oscar Patricia Quentin Rafael Samantha Tristan Vanessa Warren Ysabel Zachary".split()
LAST_NAMES = "Abad Alonzo Beltran Cabral Castillo Delgado Domingo Espino Fajardo Galang Hidalgo Ilagan Javier Lacson Manalo Navarro Ocampo Pascual Quizon Ramos Salazar Tolentino Uy Velasco Yap Zamora".split()

PROGRAMS = {
    "BSCS": ("BS Computer Science", ["Use computing and mathematics to solve real problems", "Design and build software that meets a need", "Test and improve a solution with evidence", "Work well in a team and explain technical work"]),
    "BSIT": ("BS Information Technology", ["Set up and support computer systems", "Build secure applications for an organization", "Manage data so people can rely on it"]),
}
# Code, name, section, number of students, and what students learn
CLASSES = [
    ("CSC124", "Data Structures and Algorithms", "CS2A", 32, ["Choose the right data structure for a problem", "Write and test algorithms for searching and sorting", "Compare algorithms by time and memory", "Use trees and graphs in a working program"]),
    ("CSC101", "Introduction to Programming", "CS1B", 40, ["Write programs with conditions and loops", "Split a program into functions", "Find and fix errors in a program"]),
    ("ITE181", "Web Application Development", "IT3A", 28, ["Build pages that work on every screen", "Save and read data safely", "Put an application online"]),
    ("MAT115", "Discrete Mathematics", "CS1A", 38, ["Write clear proofs", "Count with permutations and combinations", "Model a problem with graphs"]),
    ("CSC151", "Database Systems", "CS3A", 30, ["Design tables without repeated data", "Answer questions with SQL", "Keep data correct with transactions"]),
    ("STT101", "Statistics for Computing", "CS2B", 35, ["Summarize data with the right measures", "Test an idea with a sample", "Explain results in plain words"]),
]
CATEGORIES = [("Quizzes", 0.25), ("Projects", 0.25), ("Midterm exam", 0.2), ("Final exam", 0.3)]
# Title, type, category, date, highest score, and the numbers of its learning outcomes
ASSESSMENTS = [
    ("Quiz 1", "Quiz", 0, "2026-09-02", 20, (1,)), ("Quiz 2", "Quiz", 0, "2026-10-14", 25, (2,)), ("Quiz 3", "Quiz", 0, "2026-11-18", 30, (3,)),
    ("Project 1", "Project", 1, "2026-10-28", 50, (1, 2)), ("Project 2", "Project", 1, "2026-12-02", 100, (3, 4)),
    ("Midterm", "Exam", 2, "2026-10-07", 80, (1, 2)), ("Final", "Exam", 3, "2026-12-14", 100, (3, 4)),
]


def fill_database(cursor):
    """One teacher with six classes. The same every time, so new screenshots only differ where the design does."""
    chance = random.Random(7)

    def add(table, **values):
        cursor.execute(f"INSERT INTO {table} ({', '.join(values)}) VALUES ({', '.join(['%s'] * len(values))}) RETURNING *", list(values.values()))
        return cursor.fetchone()[0]

    cursor.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    cursor.execute((PROJECT / "database" / "schema.sql").read_text(encoding="utf-8"))
    cursor.execute("SET search_path TO public")
    college = add("colleges", code="CCS", name="College of Computer Studies")
    department = add("departments", name="Computer Science", college_id=college)
    teacher = add("users", name=TEACHER[0], email=TEACHER[1], status="active", department_id=department)
    add("users", name="Ramon Villar", email="ramon.villar@example.com", role="admin", status="active")  # or the app warns that there is none
    term = add("terms", academic_year="2026-2027", semester=1)
    programs, outcomes = {}, {}
    for code, (name, texts) in PROGRAMS.items():
        programs[code] = add("programs", code=code, name=name, college_id=college, department_id=department)
        outcomes[code] = [add("outcomes", program_id=programs[code], code=f"PO{order}", description=text, display_order=order) for order, text in enumerate(texts, 1)]

    names = [(first, last) for first in FIRST_NAMES for last in LAST_NAMES]
    chance.shuffle(names)
    students = [
        add("students", student_number=f"2099-{number:04}", first_name=first, last_name=last, year_level=chance.randint(1, 4),
            program_id=programs["BSIT" if number % 4 == 0 else "BSCS"], email=f"student{number}@example.com")
        for number, (first, last) in enumerate(names[:120], 1)
    ]

    for code, name, section, size, learning in CLASSES:
        course = add("courses", code=code, name=name, department_id=department)
        for program in programs.values():
            add("program_courses", program_id=program, course_id=course, type="major", curriculum_year=2026)
        class_id = add("classes", course_id=course, term_id=term, section_code=section, teacher_id=teacher, absence_limit=4)
        los = [add("learning_outcomes", class_id=class_id, number=number, description=text) for number, text in enumerate(learning, 1)]
        for at, lo in enumerate(los):
            for listed in outcomes.values():
                add("learning_outcome_links", learning_outcome_id=lo, outcome_id=listed[at % len(listed)])
        categories = [add("grade_categories", class_id=class_id, name=title, weight=weight, display_order=order) for order, (title, weight) in enumerate(CATEGORIES, 1)]
        assessments = []
        for title, kind, category, day, highest, numbers in ASSESSMENTS:
            item = add("assessments", class_id=class_id, title=title, description=f"{title} of {name}"[:128], type=kind, date_given=day, max_score=highest, category_id=categories[category])
            for number in {min(number, len(los)) for number in numbers}:
                add("assessment_learning_outcomes", assessment_id=item, learning_outcome_id=los[number - 1], class_id=class_id)
            assessments.append((item, highest))
        # In the order of the screens, so what is special about someone can be in the first rows
        listed = sorted(chance.sample(students, size), key=lambda student: names[student - 1][::-1])
        enrolled = [(add("enrollments", class_id=class_id, student_id=student), chance.gauss(0.76, 0.12)) for student in listed]
        for at, (enrollment, level) in enumerate(enrolled):
            for number, (item, highest) in enumerate(assessments):
                if (at, number) in ((2, 1), (15, 6)):
                    continue  # a missing score, so the final grade is INC
                part = min(1, max(0.2, level + chance.gauss(0, 0.09)))
                # The database already made an empty score for every student and assessment
                cursor.execute("UPDATE scores SET score = %s WHERE enrollment_id = %s AND assessment_id = %s", (round(part * highest), enrollment, item))
        last_day = ["present", "late", "present", "absent", "present", "excused"]
        for week in range(16):
            for day, label in ((0, "Lecture"), (2, "Lab")):
                held_on = date(2026, 8, 24) + timedelta(weeks=week, days=day)
                session = add("attendance_sessions", class_id=class_id, held_on=held_on, label=label)
                for at, (enrollment, _) in enumerate(enrolled):
                    status = chance.choices(["present", "late", "absent", "excused"], (84, 8, 5, 3))[0]
                    if (week, label) == (15, "Lab") and at < len(last_day):
                        status = last_day[at]
                    note = "Medical certificate" if status == "excused" else None
                    add("attendance_marks", session_id=session, enrollment_id=enrollment, class_id=class_id, status=status, note=note)
    return teacher


def take_pictures(address, token):
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as tool:
        for options in ({"channel": "chrome"}, {"channel": "msedge"}, {}):
            try:
                browser = tool.chromium.launch(**options)
                break
            except Error:
                continue
        else:
            sys.exit("Install Chrome or Edge first.")

        def open_page(size, is_phone=False):
            context = browser.new_context(viewport={"width": size[0], "height": size[1]}, device_scale_factor=SHARPNESS, is_mobile=is_phone, has_touch=is_phone,
                                          base_url=address, reduced_motion="reduce", locale="en-US", timezone_id="Asia/Manila")
            context.add_cookies([{"name": "auth_token", "value": token, "url": address}])
            context.route(lambda url: not url.startswith(address), lambda route: route.abort())  # nothing from outside
            return context.new_page()

        def save(page, name):
            page.wait_for_function("!document.querySelector('.animate-pulse') && document.fonts.status === 'loaded'")
            if page.get_by_text("Needs setup").count():
                sys.exit(f"{name} shows a class that needs setup.")
            path = FOLDER / f"{name}-{VERSION}.png"
            page.screenshot(path=path)
            size = path.stat().st_size
            print(f"{path.relative_to(PROJECT)}: {size / 1000:.0f} KB")
            if size >= LARGEST:
                sys.exit("This file is too large. Lower SHARPNESS.")

        FOLDER.mkdir(exist_ok=True)
        page = open_page(DESKTOP)
        page.goto("/dashboard")
        page.get_by_role("heading", name=CLASSES[0][1]).wait_for()
        save(page, "home")
        page.goto("/classes/1/overview")
        page.get_by_role("heading", name="Final grades").wait_for()
        save(page, "overview")
        page.goto("/classes/1/grades")
        page.get_by_role("grid").wait_for()
        save(page, "grades")
        page.get_by_role("group", name="View").get_by_role("button").nth(1).click()
        page.get_by_text("reached the target").first.wait_for()
        save(page, "outcome-results")
        page.goto("/classes/1/attendance")
        page.get_by_role("button", name="Mark all present").wait_for()
        save(page, "take-attendance")
        page = open_page(PHONE, is_phone=True)
        page.goto("/classes/1/attendance")
        page.get_by_role("button", name="Mark all present").wait_for()
        page.get_by_role("combobox", name="Class day", exact=True).evaluate("item => scrollBy(0, item.getBoundingClientRect().top - 144)")  # below the bars that stay at the top
        page.wait_for_timeout(300)
        save(page, "take-attendance-phone")
        browser.close()


def main():
    if not (PROJECT / "src/client/dist/index.html").exists():
        sys.exit("Build the screens first: npm run build --prefix src/client")
    from werkzeug.serving import WSGIRequestHandler, make_server

    from src.database import db_cursor
    from src.utils.sessions import start_session

    with db_cursor() as cursor:
        cursor.execute("SELECT current_database()")
        if cursor.fetchone()[0] != DATABASE:
            sys.exit("This is not the database for screenshots.")
        teacher = fill_database(cursor)
    from run import server as app

    class Quiet(WSGIRequestHandler):
        def log(self, *args):
            pass

    server = make_server("127.0.0.1", 0, app, threaded=True, request_handler=Quiet)
    Thread(target=server.serve_forever, daemon=True).start()
    take_pictures(f"http://127.0.0.1:{server.server_port}", start_session(teacher))
    server.shutdown()


if __name__ == "__main__":
    main()
