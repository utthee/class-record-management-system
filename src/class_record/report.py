"""
Compares the grades before and after the new rules. It only reads data.

"Before" is what the app used to show: missing scores counted as 0, and the final grade
was found before rounding. "After" comes from src/utils/grades.py. Both use the grading
scale that the class has now, so only the rules are compared.
"""
import csv
from decimal import ROUND_HALF_UP, Decimal

import click

from config import DATABASE
from ..database import db_cursor
from ..utils.class_grades import IN_SECTION, all_sections, find_high_scores, is_outdated, read_grades, stored_grades
from ..utils.grades import compute_grade, exact_percentage, find_final_grade
from ..utils.maintainer import maintainer_command

_CENT = Decimal("0.01")


def old_percentage(scores, assessments) -> float:
    """The original formula from the browser, with its tiny calculation errors."""
    # Browsers add whole-number titles first, then the rest in alphabetical order
    numbers = sorted((title for title in assessments if title.isdecimal() and str(int(title)) == title), key=int)
    others = sorted(title for title in assessments if title not in numbers)
    total = 0
    for title in [*numbers, *others]:
        score = scores.get(title)
        if score:
            total += score / assessments[title]["max_score"] * 100 * assessments[title]["weight"]
    return total


def old_grade(scores, assessments, scale) -> tuple[str, str]:
    percentage = old_percentage(scores, assessments)
    return str(Decimal(percentage).quantize(_CENT, ROUND_HALF_UP)), str(find_final_grade(percentage, scale))


def _plain(value) -> str:
    """A number with up to six decimals, without extra zeros."""
    return f"{float(value):.6f}".rstrip("0").rstrip(".")


def explain(scores, assessments, scale) -> list[str]:
    """Say why the grade is different. An empty list means that nothing changed."""
    grade = compute_grade(scores, assessments, scale)
    reasons = []
    if grade.missing:
        titles = ", ".join(grade.missing)
        if grade.percentage is None:
            reasons.append(f"Nothing is scored yet, so there is no grade. Missing: {titles}.")
        else:
            reasons.append(f"Missing scores are left out instead of counted as 0: {titles}.")

    # What is left with missing scores counted as 0 comes from rounding
    filled = {title: scores.get(title) or 0 for title in assessments}
    before, new = old_grade(filled, assessments, scale), compute_grade(filled, assessments, scale)
    exact = exact_percentage(filled, assessments)
    if exact is not None and before[0] != str(new.percentage):
        reasons.append(f"The exact result is {_plain(exact)}, and half now always rounds up: {before[0]} becomes {new.percentage}.")
    if exact is not None and before[1] != str(new.final_grade):
        reasons.append(
            f"The percentage is now rounded before finding the final grade: {_plain(exact)} counts as {new.percentage}, "
            f"so {before[1]} becomes {new.final_grade}."
        )
    return reasons


def _show(percentage, final_grade) -> str:
    return "no grade" if percentage is None else f"{percentage}% (grade {final_grade})"


COLUMNS = (
    "academic_year", "semester", "subject", "section", "student_id", "last_name", "first_name",
    "percentage_before", "final_grade_before", "percentage_after", "final_grade_after", "incomplete", "changed", "explanation",
    "stored_percentage", "old_zeros_to_review",
)


@click.command("grade-report")
@click.option("--csv", "csv_path", type=click.Path(dir_okay=False), help="Also save every student to a new CSV file.")
@maintainer_command
def grade_report(csv_path):
    """Compare every grade before and after the new rules. Changes nothing."""
    click.echo(f"Database: {DATABASE} (read only)\n")
    rows, notes, changed_total = [], [], 0
    with db_cursor() as cursor:
        # PostgreSQL itself refuses any change after this line
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cursor.execute(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'takes' AND column_name = 'needs_review'"
        )
        if cursor.fetchone() is None:
            raise click.ClickException("Run the migrations on this copy of the database first.")

        for section in all_sections(cursor):
            section_code, subject_code, academic_year, semester = section
            name = f"{subject_code} {section_code}, {academic_year} semester {semester}"
            cursor.execute(f"SELECT title, max_score, weight FROM assessment WHERE {IN_SECTION}", section)
            assessments = {title: {"max_score": max_score, "weight": weight} for title, max_score, weight in cursor.fetchall()}
            cursor.execute(
                f"SELECT student_id, last_name, first_name FROM students JOIN enrolls USING (student_id) "
                f"WHERE {IN_SECTION} ORDER BY last_name, first_name, student_id",
                section
            )
            students = cursor.fetchall()
            cursor.execute(f"SELECT grading_scale FROM section WHERE {IN_SECTION}", section)
            scale = cursor.fetchone()[0]
            grades, stored = read_grades(cursor, section), stored_grades(cursor, section)

            lines, old_zeros, outdated, too_high = [], 0, 0, 0
            for student_id, last_name, first_name in students:
                result = grades[student_id]
                before = old_grade(result.scores, assessments, scale)
                percentage, final_grade, missing = result.grade
                reasons = explain(result.scores, assessments, scale) if assessments else []
                old_zeros += len(result.needs_review)
                outdated += is_outdated(stored[student_id], percentage)
                too_high += sum(
                    score is not None and score > assessments[title]["max_score"] for title, score in result.scores.items()
                )
                if reasons:
                    lines.append(
                        f"  {student_id} {first_name} {last_name}: {_show(*before)} -> {_show(percentage, final_grade)}"
                        f"{', Incomplete' if missing else ''}"
                    )
                    lines += [f"      {reason}" for reason in reasons]
                    changed_total += 1
                rows.append((
                    academic_year, semester, subject_code, section_code, student_id, last_name, first_name,
                    *(before if assessments else ("", "")), percentage, final_grade, "yes" if missing else "no",
                    "yes" if reasons else "no", " ".join(reasons), stored[student_id], len(result.needs_review)
                ))

            changed = sum(line.startswith("  ") and not line.startswith("      ") for line in lines)
            click.echo(f"{name}: {len(students)} students, {changed} changed")
            for line in lines:
                click.echo(line)

            weight = round(sum(a["weight"] for a in assessments.values()) * 100, 2)
            if assessments and weight != 100:
                notes.append(f"{name}: weights add up to {weight:g}%.")
            if old_zeros:
                notes.append(f"{name}: {old_zeros} old zeros to review. They count as 0 until then.")
            if too_high:
                notes.append(f"{name}: {too_high} scores are above the highest score. They still count.")
            if outdated:
                notes.append(f"{name}: {outdated} stored percentages are out of date. recalculate-grades will update them.")

    click.echo(f"\n{len(rows)} grades checked, {changed_total} changed.")
    if notes:
        click.echo("\nGood to know:")
        for note in notes:
            click.echo(f"  {note}")
    if csv_path:
        # The first characters let Excel read names like Peña correctly
        with open(csv_path, "x", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(COLUMNS)
            writer.writerows(rows)
        click.echo(f"\nSaved to {csv_path}")


@click.command("check-scores")
@maintainer_command
def check_scores():
    """List saved scores above the highest score, in every class. Changes nothing."""
    click.echo(f"Database: {DATABASE} (read only)")
    total = 0
    with db_cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cursor.execute("SELECT student_id, first_name || ' ' || last_name FROM students")
        names = dict(cursor.fetchall())
        sections = all_sections(cursor)
        for section in sections:
            found = find_high_scores(cursor, section)
            if not found:
                continue
            total += len(found)
            section_code, subject_code, academic_year, semester = section
            click.echo(f"\n{subject_code} {section_code}, {academic_year} semester {semester}: {len(found)}")
            for item in found:
                outcomes = ", ".join(f"LO{code}" for code in item["learning_outcomes"]) or "no learning outcome"
                click.echo(f"  {names[item['student_id']]} ({item['student_id']}), {item['title']}: {item['score']:g} of {item['max_score']}, {outcomes}")
    if total:
        click.echo(f"\n{total} {'score is' if total == 1 else 'scores are'} above the highest score, in {len(sections)} classes checked. "
                   "Only the teacher can correct them.")
    else:
        click.echo(f"\nNo score is above the highest score, in {len(sections)} classes checked.")
