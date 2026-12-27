"""
How the Excel file of a class looks. It only writes what class_export.py read, and calculates nothing.

Every name comes from a person, so it is always written as text. Excel would run a text that starts with
=, +, - or @ as a formula, also when someone edits the cell later. The quote prefix keeps that from
happening, and is not a part of the text.
"""
from datetime import datetime
from io import BytesIO
from math import ceil

import xlsxwriter

from ..attendance.attendance_rules import STATUSES
from ..attendance.model import is_before
from ..school_logo.logo import ALT_TEXT, Logo, with_print_size
from ..utils.app_name import FULL_NAME
from .grade_rules import EQUALLY, INCOMPLETE

MAROON, TINT, GRAY, LINE, WARN, WARN_TINT, SOFT = "#7D1419", "#FBECED", "#F4F3F5", "#C9C4CB", "#8A4B00", "#FDF1DC", "#625B65"
PERCENT = '0.00"%"'  # the number is the percentage itself, as in the app
PERCENT_SO_FAR, GRADE_SO_FAR = '0.00"% so far"', '0.00" so far"'
PAGE_WIDTH = 1040  # what fits on landscape A4 at 100%, in pixels
SMALLEST_PRINT = 0.6
LINE_HEIGHT = 15.75
NOT_ENOUGH = "Not enough data"
LOGO_PAPER_HEIGHT = 0.55  # inches, in the header of a page


class Sheet:
    """A sheet with a print setup, that never writes text as a formula."""

    def __init__(self, book, name: str, footer: str):
        self.book, self.widths = book, []
        self.sheet = book.file.add_worksheet(name)
        self.sheet.set_landscape()
        self.sheet.set_paper(9)  # A4
        self.sheet.set_margins(left=0.4, right=0.4, top=0.5, bottom=0.6)
        self.set_paper_footer(footer)
        self.sheet.hide_gridlines(2)

    def set_paper_footer(self, text: str):
        self.sheet.set_footer(f"&L&8{_after_size(for_paper(text, 200))}&R&8Page &P of &N", {"scale_with_doc": False})

    def text(self, row, col, value, **style):
        if not value:
            self.sheet.write_blank(row, col, None, self.book.style(**style))
            return
        value = str(value)
        if value.startswith(("=", "+", "-", "@", "\t", "\r")):
            style["quote_prefix"] = True
        self.sheet.write_string(row, col, value, self.book.style(**style))

    def number(self, row, col, value, **style):
        """An empty cell for None, never a 0."""
        if value is None:
            self.sheet.write_blank(row, col, None, self.book.style(**style))
        else:
            self.sheet.write_number(row, col, float(value), self.book.style(**style))

    def date(self, row, col, value, **style):
        style = self.book.style(num_format="mmm d, yyyy", **style)
        if value is None:
            self.sheet.write_blank(row, col, None, style)
        else:
            self.sheet.write_datetime(row, col, value, style)

    def merged(self, first_row, first_col, last_row, last_col, value, **style):
        if (first_row, first_col) != (last_row, last_col):
            self.sheet.merge_range(first_row, first_col, last_row, last_col, "", self.book.style(**style))
        self.text(first_row, first_col, value, **style)

    def set_widths(self, widths: list[int]):
        self.widths = widths
        for col, width in enumerate(widths):
            self.sheet.set_column(col, col, width)

    def fit_height(self, row, *cells):
        """Make a row high enough for its longest text. cells are (text, width of the column)."""
        lines = max(count_lines(text, width) for text, width in cells)
        self.sheet.set_row(row, LINE_HEIGHT * lines + 1.5)

    def is_one_page_wide(self) -> bool:
        """If all columns fit next to each other on paper, and stay readable."""
        return sum(7 * value + 5 for value in self.widths) * SMALLEST_PRINT <= PAGE_WIDTH

    def write_top(self, title: str, notes: list[str], paper_notes: list[str], end: tuple[int, int], logo: Logo | None = None):
        """
        The title and notes above a table that ends at the cell `end`. On paper, a table of several pages wide
        would cut them off. So there they are in the header of every page, in the shorter words of paper_notes. The logo is in the
        first column, with the text beside it. The rows are as high as without it, so the table starts where it did.
        """
        first = 1 if logo else 0
        self.text(0, first, title, bold=True, font_size=16, font_color=MAROON)
        self.sheet.set_row(0, 24)
        one_page = self.is_one_page_wide()
        height = 24
        for row, note in enumerate(notes, 1):
            style = {} if row == 1 else {"font_color": SOFT}
            lines = count_lines(note, sum(self.widths)) if one_page else 1
            height += LINE_HEIGHT * lines + 1.5 if one_page else 15  # 15 is the height of a row in Excel
            if one_page:
                size = next((size for size in (11, 10, 9, 8) if count_lines(note, sum(self.widths[first:]) * 11 / size) <= lines), 8)
                self.merged(row, first, row, end[1], note, text_wrap=True, font_size=size, **style)
                self.sheet.set_row(row, LINE_HEIGHT * lines + 1.5)
            else:
                self.text(row, first, note, **style)
        if logo:
            self._add_logo(logo, height * 4 / 3)
        if one_page:
            return
        lines = "\n".join(for_paper(note, 85) for note in paper_notes)
        # A digit right after a font size would be a part of it, so the notes start after the line break
        text = f'&"Calibri,Bold"&12{_after_size(for_paper(title, 190 - len(lines)))}&"Calibri,Regular"&8\n{lines}'
        if logo:
            picture = BytesIO(with_print_size(logo, LOGO_PAPER_HEIGHT))
            self.sheet.set_header(f"&L&G&C{text}", {"image_left": "logo.png", "image_data_left": picture, "scale_with_doc": False})
        else:
            self.sheet.set_header(f"&L{text}", {"scale_with_doc": False})
        self.sheet.set_margins(left=0.4, right=0.4, top=0.95, bottom=0.6)
        self.sheet.print_area(len(notes) + 1, 0, *end)

    def _add_logo(self, logo: Logo, room: float):
        """In the first column, in the middle of the rows above the table. `room` is how high they are, in pixels."""
        width = 7 * self.widths[0] + 5
        scale = min((room - 10) / logo.height, (width - 12) / logo.width)
        self.sheet.insert_image(0, 0, "logo.png", {
            "image_data": BytesIO(with_print_size(logo, logo.height / 96)), "x_scale": scale, "y_scale": scale, "description": ALT_TEXT, "object_position": 3,
            "x_offset": round((width - logo.width * scale) / 2), "y_offset": round((room - logo.height * scale) / 2),
        })

    def fit_page(self, repeated_columns: int = 0):
        """One page wide if it stays readable, or as many as it needs."""
        if self.is_one_page_wide():
            self.sheet.fit_to_pages(1, 0)
        else:
            self.sheet.set_print_scale(round(SMALLEST_PRINT * 100))
            if repeated_columns:
                self.sheet.repeat_columns(0, repeated_columns - 1)


class Book:
    def __init__(self, title: str, author: str):
        self.output, self.styles = BytesIO(), {}
        self.file = xlsxwriter.Workbook(self.output, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False, "strings_to_numbers": False})
        self.file.set_properties({"title": title, "author": author, "comments": FULL_NAME})

    def style(self, **changes):
        key = tuple(sorted(changes.items()))
        if key not in self.styles:
            self.styles[key] = self.file.add_format({"font_name": "Calibri", "font_size": 11, "valign": "vcenter", **changes})
        return self.styles[key]

    def finish(self) -> bytes:
        self.file.close()
        return self.output.getvalue()


def for_paper(text: str, length: int) -> str:
    """For the header or footer of a page. Excel allows 255 characters in one, and & starts a command there."""
    escaped = text.replace("&", "&&")
    while len(escaped) > length:
        text = text[:-1]
        escaped = f"{text.rstrip()}…".replace("&", "&&")
    return escaped


def _after_size(text: str) -> str:
    return f" {text}" if text[:1].isdigit() else text


def count_lines(text: str, width: float) -> int:
    """How many lines a text needs in a column. Words move to the next line, and very long ones are cut."""
    lines, used, width = 1, 0, max(1, int(width) - 1)
    for word in str(text or "").split():
        size = len(word)
        if used and used + 1 + size > width:
            lines, used = lines + 1, 0
        used += size + (1 if used else 0)
        if used > width:
            lines, used = lines + ceil(used / width) - 1, used % width or width
    return lines


CELL = {"border": 1, "border_color": LINE}
WRAPPED = {**CELL, "text_wrap": True}
HEAD = {**WRAPPED, "bold": True, "bg_color": GRAY}
CENTERED = {**HEAD, "align": "center"}
SECTION = {"bold": True, "font_size": 13, "font_color": MAROON}


def build_workbook(data: dict, logo: Logo | None = None) -> bytes:
    info = data["class"]
    name = f"{info['course_code']} {info['section_code']}"
    term = f"{info['semester']}, A.Y. {info['academic_year'].replace('-', '–')}"
    book = Book(f"{name}, {term}", info["teacher"])
    footer = f"{name}, {term}. {FULL_NAME}"
    _write_record(Sheet(book, "Class record", footer), data, name, term, logo)
    _write_summary(Sheet(book, "Summary", footer), data, name, term)
    if data["sessions"]:
        _write_attendance(Sheet(book, "Attendance", footer), data, name, term)
    if data["learning_outcomes"]:
        _write_outcomes(Sheet(book, "Outcomes", footer), data)
    return book.finish()


def full_name(student: dict) -> str:
    return f"{student['last_name']}, {student['first_name']}"


def status_of(grade) -> str:
    """The same words as the printed Report of Grades."""
    if grade.is_incomplete:
        return "Incomplete"
    return "Passing" if grade.final_grade <= 3 else "Failed"


def weight_format(weight) -> str:
    """25%, 12.5% or 8.33%. The number in the cell is always exact."""
    hundredths = round(float(weight) * 10000, 6)
    return "0%" if hundredths % 100 == 0 else "0.0%" if hundredths % 10 == 0 else "0.00%"


# ---- Class record

CATEGORY, TITLE, HIGHEST, WEIGHT, FIRST = 3, 4, 5, 6, 7  # rows


def _write_record(page: Sheet, data: dict, name: str, term: str, logo: Logo | None):
    info, students = data["class"], data["students"]
    groups = [category for category in data["categories"] if category["assessments"]]
    items = [item for category in groups for item in category["assessments"]]
    attendance = next((category for category in data["categories"] if category["is_attendance"]), None)
    extra = [16] if attendance else []
    # A long title gets a wider column, and a long category at least three lines
    item_widths = {item["id"]: min(26, max(11, len(item["title"]) // 4 + 3, *(len(word) + 2 for word in item["title"].split()))) for item in items}
    for category in groups:
        needed = (len(category["name"]) + 8) / 3 + 3
        ids = [item["id"] for item in category["assessments"]]
        while sum(item_widths[key] for key in ids) < needed:
            for key in ids:
                item_widths[key] += 1
    names = [full_name(student) for student in students]
    number_width = max(15, *(len(student["student_number"]) + 2 for student in students))
    name_width = min(34, max(22, *(len(text) + 2 for text in names)))
    program_width = max(10, *(len(student["program"] or "") + 2 for student in students))
    page.set_widths([number_width, name_width, program_width, *item_widths.values(), *extra, 15, 11, 13, 13])

    end = 3 + len(items) + len(extra)
    today = f"{datetime.now():%B} {datetime.now().day}, {datetime.now().year}"
    size = f"{len(students)} {'student' if len(students) == 1 else 'students'}"
    page.write_top(f"{name}: {info['course_name']}", [
        f"{term}. Teacher: {info['teacher']}. {size}.",
        f"Exported on {today}. A blank score is not scored yet. Until every counted score is there, the final grade is {INCOMPLETE}, and the rest is only so far.",
    ], [f"{term}. {size}. Exported on {today}.", f"Blank: not scored yet. {INCOMPLETE}: some counted work is missing."], (FIRST + len(students) - 1, end + 3), logo)
    head = {**CENTERED, "bg_color": MAROON, "font_color": "#FFFFFF"}
    page.merged(CATEGORY, 0, CATEGORY, 2, "Category", **{**head, "align": "left"})
    for col, text in enumerate(("Student number", "Name", "Program")):
        page.text(TITLE, col, text, **HEAD)
    page.merged(HIGHEST, 0, HIGHEST, 2, "Highest possible score", **{**HEAD, "bold": False})
    page.merged(WEIGHT, 0, WEIGHT, 2, "Weight in the final grade", **{**HEAD, "bold": False})
    page.merged(CATEGORY, end, CATEGORY, end + 3, "Result", **head)
    for col, text in enumerate(("Percentage", "Final grade", "Grade so far", "Status")):
        page.merged(TITLE, end + col, WEIGHT, end + col, text, **CENTERED)

    col, category_cells = 3, []
    for category in groups:
        size = len(category["assessments"])
        label = f"{category['name']} ({float(category['weight']) * 100:.4g}%)"
        # A wide one can go over two pages, so its name starts at the left
        page.merged(CATEGORY, col, CATEGORY, col + size - 1, label, **{**head, "align": "left" if size > 6 else "center"})
        category_cells.append((label, sum(item_widths[item["id"]] for item in category["assessments"])))
        for item in category["assessments"]:
            page.text(TITLE, col, item["title"], **CENTERED)
            page.number(HIGHEST, col, item["max_score"], **{**CENTERED, "bold": False})
            if item["is_counted"]:
                page.number(WEIGHT, col, item["share"], num_format=weight_format(item["share"]), **{**CENTERED, "bold": False})
            else:
                page.text(WEIGHT, col, "Not counted", **{**CENTERED, "font_color": WARN, "bg_color": WARN_TINT})
            col += 1
    if attendance:
        label = f"{attendance['name']} ({float(attendance['weight']) * 100:.4g}%)"
        page.text(CATEGORY, col, label, **head)
        category_cells.append((label, extra[0]))
        page.text(TITLE, col, "Attendance rate", **CENTERED)
        page.number(HIGHEST, col, 100, num_format='0"%"', **{**CENTERED, "bold": False})
        page.number(WEIGHT, col, attendance["weight"], num_format=weight_format(attendance["weight"]), **{**CENTERED, "bold": False})
    page.fit_height(CATEGORY, *category_cells)
    page.fit_height(TITLE, *((item["title"], item_widths[item["id"]]) for item in items))

    for row, (student, text) in enumerate(zip(students, names), FIRST):
        result, grade = student["result"], student["result"].grade
        page.text(row, 0, student["student_number"], **CELL)
        page.text(row, 1, text, **WRAPPED)
        page.text(row, 2, student["program"], **CELL)
        for col, item in enumerate(items, 3):
            style = {**CELL, "align": "right"}
            if (student["student_number"], item["title"]) in data["high_scores"]:
                style |= {"bg_color": WARN_TINT, "font_color": WARN, "bold": True}
            elif not item["is_counted"]:
                style |= {"font_color": SOFT, "italic": True}
            page.number(row, col, result.scores.get(item["title"]), **style)
        if attendance:
            if result.attendance.is_marked and result.attendance.result is None:
                page.text(row, end - 1, "Excused", align="right", font_color=SOFT, **CELL)
            else:
                page.number(row, end - 1, student["attendance"]["rate"], num_format=PERCENT, **CELL)
        centered = {**CELL, "align": "center"}
        if grade.is_incomplete:
            marked = {**centered, "font_color": WARN, "bg_color": WARN_TINT, "bold": True}
            page.number(row, end, grade.percentage, num_format=PERCENT_SO_FAR, **CELL)
            page.text(row, end + 1, INCOMPLETE, **marked)
            page.number(row, end + 2, grade.final_grade, num_format=GRADE_SO_FAR, **centered)
            page.text(row, end + 3, status_of(grade), **marked)
        else:
            page.number(row, end, grade.percentage, num_format=PERCENT, **CELL)
            page.number(row, end + 1, grade.final_grade, num_format="0.00", bold=True, **centered)
            page.text(row, end + 2, "", **centered)
            page.text(row, end + 3, status_of(grade), **centered)
        page.fit_height(row, (text, name_width))

    page.sheet.freeze_panes(FIRST, 2)
    page.sheet.repeat_rows(CATEGORY, WEIGHT)
    page.fit_page(repeated_columns=2)


# ---- Summary

def _write_summary(page: Sheet, data: dict, name: str, term: str):
    info, students, categories = data["class"], data["students"], data["categories"]
    page.set_widths([36, 25, 26, 14])
    page.text(0, 0, "Summary", bold=True, font_size=16, font_color=MAROON)
    page.sheet.set_row(0, 24)
    row = 1
    for label, value in (
        ("Course", f"{info['course_code']}: {info['course_name']}"), ("Section", info["section_code"]), ("Term", term), ("Teacher", info["teacher"]), ("Made with", FULL_NAME),
    ):
        page.text(row, 0, label, bold=True)
        page.text(row, 1, value)
        row += 1
    page.text(row, 0, "Students", bold=True)
    page.number(row, 1, len(students), align="left")
    row += 1

    notes = _find_notes(data)
    if notes:
        page.text(row + 1, 0, "Check this first", **{**SECTION, "font_color": WARN})
        row += 2
        for note in notes:
            page.merged(row, 0, row, 3, note, text_wrap=True, bg_color=WARN_TINT, font_color=WARN)
            page.fit_height(row, (note, sum(page.widths)))
            row += 1

    page.text(row + 1, 0, "Grade categories", **SECTION)
    row += 2
    _write_heading(page, row, ("Category", ""), ("Weight", "right"), ("How assessments count", "center"), ("Assessments", "right"))
    for category in categories:
        row += 1
        page.text(row, 0, category["name"], **WRAPPED)
        page.number(row, 1, category["weight"], num_format=weight_format(category["weight"]), **CELL)
        page.text(row, 2, "From attendance" if category["is_attendance"] else "Equally" if category["counting"] == EQUALLY else "By points", align="center", **CELL)
        page.number(row, 3, len(category["assessments"]), **CELL)
        page.fit_height(row, (category["name"], page.widths[0]))
    total = sum(category["weight"] for category in categories)
    row += 1
    page.text(row, 0, "Total", **HEAD)
    page.number(row, 1, total, num_format=weight_format(total), **HEAD)
    page.text(row, 2, "", **HEAD)
    page.number(row, 3, sum(len(category["assessments"]) for category in categories), **HEAD)

    page.text(row + 2, 0, "Grading scale and final grades", **SECTION)
    row += 3
    _write_heading(page, row, ("Final grade", ""), ("Percentage", ""), ("Students with this grade", "right"))
    for item in data["scale"]:
        row += 1
        page.number(row, 0, item["final_grade"], num_format="0.00", align="left", bold=True, **CELL)
        page.text(row, 1, item["range"], **CELL)
        page.number(row, 2, item["students"], **CELL)
    incomplete = sum(student["result"].grade.is_incomplete for student in students)
    for label, text, number, style in (
        (INCOMPLETE, "Counted work is missing", incomplete, CELL), ("Total", "", sum(item["students"] for item in data["scale"]) + incomplete, HEAD),
    ):
        row += 1
        page.text(row, 0, label, **{**style, "bold": True})
        page.text(row, 1, text, **style)
        page.number(row, 2, number, **style)
    page.fit_page()


def _write_heading(page: Sheet, row: int, *headings):
    """headings are (text, align), and the numbers below are on the right."""
    for col, (text, align) in enumerate(headings):
        page.text(row, col, text, align=align or "left", **HEAD)
    page.fit_height(row, *((text, width) for (text, _), width in zip(headings, page.widths)))


def _find_notes(data: dict) -> list[str]:
    """The same warnings that the app shows before the export, for whoever opens the file later."""
    notes = []
    total = round(sum(category["weight"] for category in data["categories"]) * 100, 2)
    if total != 100:
        notes.append(f"Weights add up to {float(total):g}%, not 100%, so the percentages are too {'low' if total < 100 else 'high'}.")
    if data["high_scores"]:
        notes.append(f"Scores above the highest possible score: {len(data['high_scores'])}. They are marked in the class record, and grades that use them may be wrong.")
    zeros = sum(len(student["result"].needs_review) for student in data["students"])
    if zeros:
        notes.append(f"Old zeros that are not reviewed yet: {zeros}. They may be missing scores, and count as 0 until the teacher decides.")
    return notes


# ---- Attendance

LETTERS = {"present": "P", "late": "L", "absent": "A", "excused": "E"}
MARKS = {"late": {"bg_color": WARN_TINT, "font_color": WARN}, "absent": {"bg_color": "#FDEAEA", "font_color": "#B3131F", "bold": True}, "excused": {"bg_color": GRAY}}
LIMIT_TEXTS = {"near": "Near the limit", "at": "At the limit", "over": "Over the limit"}


def _write_attendance(page: Sheet, data: dict, name: str, term: str):
    students, sessions, settings = data["students"], data["sessions"], data["attendance_settings"]
    limit, joined = settings["absence_limit"], any(student["attendance"]["joined_on"] for student in students)
    totals = [*((status.title(), 9) for status in STATUSES), ("Not marked", 9), ("Rate", 10), *([("Absence limit", 15)] if limit else []), *([("Joined on", 13)] if joined else [])]
    names = [full_name(student) for student in students]
    page.set_widths([
        max(15, *(len(student["student_number"]) + 2 for student in students)), min(34, max(22, *(len(text) + 2 for text in names))),
        *(width for _, width in totals), *[8] * len(sessions),
    ])
    late = f"{float(settings['late_percent']):g}%"
    summary = f"{term}. {len(sessions)} class {'day' if len(sessions) == 1 else 'days'}.{f' The absence limit is {limit}.' if limit else ''}"
    page.write_top(f"{name}: Attendance", [
        summary,
        "P is Present, L is Late, A is Absent, E is Excused. A dash is not marked, which is not an absence. An empty cell is from before the student joined.",
        f"The rate counts Present as 100%, Late as {late} and Absent as 0%. Excused and not marked are left out.",
    ], [summary, "P Present, L Late, A Absent, E Excused, – not marked, empty: not joined yet"], (4 + len(students), 1 + len(totals) + len(sessions)))
    if not page.is_one_page_wide():
        page.set_paper_footer(f"Rate: Present counts 100%, Late {late} and Absent 0%. Excused and not marked are left out.")

    head, first = 4, 2 + len(totals)
    page.text(head, 0, "Student number", **HEAD)
    page.text(head, 1, "Name", **HEAD)
    for col, (title, _) in enumerate(totals, 2):
        page.text(head, col, title, **CENTERED)
    days = [f"{session['held_on']:%b} {session['held_on'].day} {session['label']}".strip() for session in sessions]
    for col, text in enumerate(days, first):
        page.text(head, col, text, **CENTERED)
    page.fit_height(head, *totals, *((text, 8) for text in days))

    for row, (student, text) in enumerate(zip(students, names), head + 1):
        mine, centered = student["attendance"], {**CELL, "align": "center"}
        page.text(row, 0, student["student_number"], **CELL)
        page.text(row, 1, text, **WRAPPED)
        for col, field in enumerate((*STATUSES, "unmarked"), 2):
            page.number(row, col, mine[field], **centered)
        page.number(row, 7, mine["rate"], num_format=PERCENT, bold=True, **centered)
        if limit:
            page.text(row, 8, LIMIT_TEXTS.get(mine["warning"], ""), **centered, **({"font_color": WARN, "bg_color": WARN_TINT, "bold": True} if mine["warning"] else {}))
        if joined:
            page.date(row, first - 1, mine["joined_on"], **centered)
        for col, session in enumerate(sessions, first):
            status = mine["marks"].get(session["id"])
            page.text(row, col, LETTERS[status] if status else "" if is_before(session, mine) else "–", **centered, **MARKS.get(status, {}))
            if session["id"] in mine["notes"]:
                page.sheet.write_comment(row, col, mine["notes"][session["id"]], {"author": "", "x_scale": 1.5})
        page.fit_height(row, (text, page.widths[1]))
    page.sheet.freeze_panes(head + 1, 2)
    page.sheet.repeat_rows(head)
    page.fit_page(repeated_columns=2)


# ---- Outcomes

REACHED = (("Reached the target", "right"), ("Students who reached it", "right"), ("Students with a result", "right"))


def _write_outcomes(page: Sheet, data: dict):
    outcomes, students = data["learning_outcomes"], data["students"]
    page.set_widths([17, 46, 18, 14, 16, 14, 14, *[12] * max(0, len(outcomes) - 5)])
    page.text(0, 0, "Learning outcomes", bold=True, font_size=16, font_color=MAROON)
    page.sheet.set_row(0, 24)
    row = 1
    _write_heading(page, row, ("Outcome", ""), ("Description", ""), ("Target", "right"), ("Class average", "right"), *REACHED)
    for outcome in outcomes:
        row += 1
        page.text(row, 0, f"LO{outcome['code']}", bold=True, **CELL)
        page.text(row, 1, outcome["description"], **WRAPPED)
        page.number(row, 2, outcome["target"], num_format='0"%"', **CELL)
        _write_result(page, row, outcome["result"])
        page.fit_height(row, (outcome["description"], page.widths[1]))

    found = data["class_outcomes"]
    if found["programs"]:
        page.text(row + 2, 0, "Program outcomes", **SECTION)
        page.text(row + 3, 0, f"The target is {found['target']}% in every class. A result is the average of the linked learning outcomes.", font_color=SOFT)
        row += 3
    for program in found["programs"]:
        row += 2
        page.text(row, 0, ": ".join(part for part in (program["code"], program["name"]) if part), bold=True)
        row += 1
        _write_heading(page, row, ("Outcome", ""), ("Description", ""), ("From", ""), ("Average", "right"), *REACHED)
        for outcome in program["outcomes"]:
            row += 1
            linked = ", ".join(f"LO{number}" for number in outcome["linked"]) or "Not linked"
            page.text(row, 0, outcome["code"], **{**WRAPPED, "bold": True})
            page.text(row, 1, outcome["description"], **WRAPPED)
            page.text(row, 2, linked, **WRAPPED)
            _write_result(page, row, outcome["result"])
            page.fit_height(row, (outcome["description"], page.widths[1]), (linked, page.widths[2]))

    page.text(row + 2, 0, "Learning outcomes per student", **SECTION)
    page.text(row + 3, 0, "A blank result means that no work for the outcome is scored yet.", font_color=SOFT)
    row += 4
    _write_heading(page, row, ("Student number", ""), ("Name", ""), *((f"LO{outcome['code']}", "right") for outcome in outcomes))
    # On paper, this list starts on its own page, and its headings are on every page after it
    page.sheet.set_h_pagebreaks([row - 2])
    page.sheet.repeat_rows(row)
    for student in students:
        row += 1
        page.text(row, 0, student["student_number"], **CELL)
        page.text(row, 1, full_name(student), **WRAPPED)
        for col, outcome in enumerate(outcomes, 2):
            page.number(row, col, student["outcomes"].get(outcome["code"]), num_format=PERCENT, **CELL)
        page.fit_height(row, (full_name(student), page.widths[1]))
    page.sheet.freeze_panes(1, 2)
    page.fit_page(repeated_columns=2)


def _write_result(page: Sheet, row: int, result: dict | None):
    if result is None:
        page.merged(row, 3, row, 6, NOT_ENOUGH, font_color=SOFT, **CELL)
        return
    page.number(row, 3, result["average"], num_format=PERCENT, **CELL)
    page.number(row, 4, result["attainment"], num_format=PERCENT, **CELL)
    page.number(row, 5, result["reached"], **CELL)
    page.number(row, 6, result["students"], **CELL)
