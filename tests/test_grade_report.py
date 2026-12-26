import csv
import random

import pytest

from src.class_record import report
from src.class_record.report import explain, old_grade
from src.database import FetchMode, execute_query
from src.utils.grades import compute_grade
from tests.conftest import CS101, SCALE, assessment


def setup(quiz, final):
    return {"Quiz": {"max_score": 50, "weight": quiz}, "Final": {"max_score": 100, "weight": final}}


NORMAL, UNDER, OVER = setup(0.4, 0.6), setup(0.4, 0.4), setup(0.7, 0.6)


# Recorded from computeRow in the browser, before the redesign
@pytest.mark.parametrize("quiz,final,assessments,percentage,final_grade", [
    (43, 77.5, NORMAL, "80.90", "1.75"),
    (0, 0, NORMAL, "0.00", "5.00"),
    (None, 80, NORMAL, "48.00", "5.00"),
    (50, 100, NORMAL, "100.00", "1.00"),
    (50, 100, UNDER, "80.00", "1.75"),
    (50, 100, OVER, "130.00", "1.00"),
    (60, 100, NORMAL, "108.00", "1.00"),
    (-5, 50, NORMAL, "26.00", "5.00"),
    (25, 50, NORMAL, "50.00", "3.00"),
    (25, 49.9934, NORMAL, "50.00", "5.00"),
])
def test_before_is_the_original_formula(quiz, final, assessments, percentage, final_grade):
    assert old_grade({"Quiz": quiz, "Final": final}, assessments, SCALE) == (percentage, final_grade)


def test_every_difference_is_explained():
    random.seed(3)
    explained = 0
    for _ in range(20000):
        assessments = {
            f"T{i}": {"max_score": random.choice([10, 15, 20, 40, 50, 60, 100]), "weight": random.randint(1, 40) / 100}
            for i in range(random.randint(1, 6))
        }
        scores = {
            title: None if random.random() < 0.05 else random.randint(0, a["max_score"] * 4) / 4
            for title, a in assessments.items()
        }
        new = compute_grade(scores, assessments, SCALE)
        is_different = old_grade(scores, assessments, SCALE) != (str(new.percentage), str(new.final_grade)) or new.is_incomplete
        assert bool(explain(scores, assessments, SCALE)) == is_different, (scores, assessments)
        explained += is_different
    assert explained > 1000


def everything():
    tables = ("section", "assessment", "students", "enrolls", "takes", "login_session", "change_log")
    return {table: sorted(map(str, execute_query(f"SELECT * FROM {table}", fetch=FetchMode.ALL))) for table in tables}


@pytest.fixture
def run(app, clean_database, teacher):
    teacher.post("/api/add/student", query_string=CS101, json={"student_id": "2099-0002"})
    teacher.post("/api/section/assessments/add", json=assessment("Quiz", weight=0.4))
    teacher.post("/api/section/assessments/add", json=assessment("Final", weight=0.4, max_score=100))
    execute_query("UPDATE takes SET score = 80 WHERE title = 'Final'")
    execute_query("UPDATE takes SET score = 0, needs_review = true WHERE title = 'Quiz' AND student_id = '2099-0002'")
    execute_query("UPDATE enrolls SET grade = 7")
    return lambda *options: app.test_cli_runner().invoke(args=["grade-report", *options])


def test_report_explains_and_changes_nothing(run, tmp_path):
    before = everything()
    path = tmp_path / "report.csv"
    result = run("--csv", str(path))
    assert result.exit_code == 0, result.output
    assert everything() == before

    for text in (
        "Database: mcs_test (read only)",
        "CS101 CS3, 2026-2027 semester 1: 2 students, 1 changed",
        "2099-0001 Ana Aquino: 32.00% (grade 5.00) -> 64.00% (grade 2.50), Incomplete",
        "Missing scores are left out instead of counted as 0: Quiz.",
        "weights add up to 80%",
        "1 old zeros to review",
        "2 stored percentages are out of date",
        "2 grades checked, 1 changed.",
    ):
        assert text in result.output, text

    with open(path, encoding="utf-8-sig") as file:
        ana, ben = csv.DictReader(file)
    assert (ana["percentage_before"], ana["percentage_after"], ana["incomplete"], ana["changed"]) == ("32.00", "64.00", "yes", "yes")
    assert (ben["percentage_before"], ben["percentage_after"], ben["changed"], ben["old_zeros_to_review"]) == ("32.00", "32.00", "no", "1")
    assert run("--csv", str(path)).exit_code != 0  # never replaces a file


def test_the_database_refuses_changes_during_the_report(run, monkeypatch):
    def write(cursor, section):
        cursor.execute("UPDATE enrolls SET grade = 1")

    monkeypatch.setattr(report, "stored_grades", write)
    before = everything()
    result = run()
    assert result.exit_code == 1 and "read-only transaction" in result.output
    assert everything() == before


def test_needs_the_migration_first(run):
    execute_query("ALTER TABLE takes DROP COLUMN needs_review")
    assert "Run the migrations" in run().output
