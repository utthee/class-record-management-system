"""
Compares the grades before and after the new rules. It only reads data.

"Before" is what the app used to show: missing scores counted as 0, and the final grade
was found before rounding. "After" comes from grade_rules.py. Both use the grading
scale that the class has now, so only the rules are compared.
"""
import csv
from decimal import ROUND_HALF_UP, Decimal

import click

from config import DATABASE
from ..database import db_cursor
from ..utils.maintainer import maintainer_command
from .class_grades import all_classes, fetch_dicts, find_high_scores, read_counted, read_grades
from .grade_rules import compute_grade, exact_percentage, find_final_grade, find_shares

_CENT = Decimal("0.01")


def old_percentage(scores, assessments) -> float:
    """
    The original formula from the browser, with its tiny calculation errors. `weight` is the share of an
    assessment in the final grade.
    """
    # Browsers add whole-number titles first, then the rest in alphabetical order
    numbers = sorted((title for title in assessments if title.isdecimal() and str(int(title)) == title), key=int)
    others = sorted(title for title in assessments if title not in numbers)
    total = 0
    for title in [*numbers, *others]:
        score = scores.get(title)
        if score:
            total += float(score) / assessments[title]["max_score"] * 100 * float(assessments[title]["weight"])
    return total


def old_grade(scores, assessments, scale) -> tuple[str, str]:
    percentage = old_percentage(scores, assessments)
    return str(Decimal(percentage).quantize(_CENT, ROUND_HALF_UP)), str(find_final_grade(percentage, scale))


def _plain(value) -> str:
    """A number with up to six decimals, without extra zeros."""
    return f"{float(value):.6f}".rstrip("0").rstrip(".")


def explain(scores, assessments, scale, categories) -> list[str]:
    """Say why the grade is different. An empty list means that nothing changed."""
    grade = compute_grade(scores, assessments, scale, categories)
    reasons = []
    if grade.missing:
        titles = ", ".join(grade.missing)
        if grade.percentage is None:
            reasons.append(f"Nothing is scored yet, so there is no grade. Missing: {titles}.")
        else:
            reasons.append(f"Missing scores are left out instead of counted as 0: {titles}.")

    # What is left with missing scores counted as 0 comes from rounding
    filled = {title: scores.get(title) or 0 for title in assessments}
    before, new = old_grade(filled, assessments, scale), compute_grade(filled, assessments, scale, categories)
    exact = exact_percentage(filled, assessments, categories)
    if exact is not None and before[0] != str(new.percentage):
        reasons.append(f"The exact result is {_plain(exact)}, and half now always rounds up: {before[0]} becomes {new.percentage}.")
    if exact is not None and before[1] != str(new.final_grade):
        reasons.append(
            f"The percentage is now rounded before finding the final grade: {_plain(exact)} counts as {new.percentage}, "
            f"so {before[1]} becomes {new.final_grade}."
        )
    return reasons


def _class_name(row) -> str:
    return f"{row['course_code']} {row['section_code']}, {row['academic_year']} semester {row['semester']}"


def _show(percentage, final_grade) -> str:
    return "no grade" if percentage is None else f"{percentage}% (grade {final_grade})"


COLUMNS = (
    "academic_year", "semester", "course", "section", "student_number", "last_name", "first_name",
    "percentage_before", "final_grade_before", "percentage_after", "final_grade_after", "incomplete", "changed", "explanation",
    "old_zeros_to_review",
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
        cursor.execute("SELECT to_regclass('public.scores') IS NOT NULL")
        if not cursor.fetchone()[0]:
            raise click.ClickException("Run the migrations on this copy of the database first.")

        for row in all_classes(cursor):
            name = _class_name(row)
            assessments, categories = read_counted(cursor, row["id"])
            attendance = [category for category in categories.values() if category["is_attendance"]]
            if attendance:
                # The old rules had none, so the reasons are about the rest of the grade
                notes.append(f"{name}: attendance counts too, and is only in the grade after.")
                categories = {key: category for key, category in categories.items() if not category["is_attendance"]}
            for title, share in find_shares(assessments, categories).items():
                assessments[title]["weight"] = share
            students = fetch_dicts(
                cursor,
                "SELECT st.id, student_number, last_name, first_name FROM students st JOIN enrollments e ON e.student_id = st.id "
                "WHERE e.class_id = %s ORDER BY last_name, first_name, student_number", (row["id"],)
            )
            [scale] = fetch_dicts(cursor, "SELECT grading_scale FROM classes WHERE id = %s", (row["id"],))
            scale = scale["grading_scale"]
            grades = read_grades(cursor, row["id"])

            lines, old_zeros, too_high = [], 0, 0
            for student in students:
                result = grades[student["id"]]
                who = (student["student_number"], student["last_name"], student["first_name"])
                before = old_grade(result.scores, assessments, scale)
                percentage, final_grade, *_ = result.grade
                reasons = explain(result.scores, assessments, scale, categories) if assessments else []
                old_zeros += len(result.needs_review)
                too_high += sum(
                    score is not None and score > assessments[title]["max_score"] for title, score in result.scores.items() if title in assessments
                )
                if reasons:
                    lines.append(
                        f"  {who[0]} {who[2]} {who[1]}: {_show(*before)} -> {_show(percentage, final_grade)}"
                        f"{', Incomplete' if result.grade.is_incomplete else ''}"
                    )
                    lines += [f"      {reason}" for reason in reasons]
                    changed_total += 1
                rows.append((
                    row["academic_year"], row["semester"], row["course_code"], row["section_code"], *who,
                    *(before if assessments else ("", "")), percentage, final_grade, "yes" if result.grade.is_incomplete else "no",
                    "yes" if reasons else "no", " ".join(reasons), len(result.needs_review)
                ))

            changed = sum(line.startswith("  ") and not line.startswith("      ") for line in lines)
            click.echo(f"{name}: {len(students)} students, {changed} changed")
            for line in lines:
                click.echo(line)

            weight = round(sum(category["weight"] for category in (*categories.values(), *attendance)) * 100, 2)
            if assessments and weight != 100:
                notes.append(f"{name}: weights add up to {float(weight):g}%.")
            if old_zeros:
                notes.append(f"{name}: {old_zeros} old zeros to review. They count as 0 until then.")
            if too_high:
                notes.append(f"{name}: {too_high} scores are above the highest score. They still count.")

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
        cursor.execute("SELECT student_number, first_name || ' ' || last_name FROM students")
        names = dict(cursor.fetchall())
        classes = all_classes(cursor)
        for row in classes:
            found = find_high_scores(cursor, row["id"])
            if not found:
                continue
            total += len(found)
            click.echo(f"\n{_class_name(row)}: {len(found)}")
            for item in found:
                outcomes = ", ".join(f"LO{code}" for code in item["learning_outcomes"]) or "no learning outcome"
                click.echo(f"  {names[item['student_number']]} ({item['student_number']}), {item['title']}: {float(item['score']):g} of {item['max_score']}, {outcomes}")
    if total:
        click.echo(f"\n{total} {'score is' if total == 1 else 'scores are'} above the highest score, in {len(classes)} classes checked. "
                   "Only the teacher can correct them.")
    else:
        click.echo(f"\nNo score is above the highest score, in {len(classes)} classes checked.")
