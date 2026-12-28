"""The logo of the school: turned on, turned off, missing and broken. Nothing else may change with it."""
import base64
import re
import struct
import zipfile
import zlib
from io import BytesIO

import pytest
from openpyxl import load_workbook

import config
from src.database import execute_query
from src.school_logo import logo as school_logo
from src.utils import email_service
from src.utils.app_name import FULL_NAME
from tests.conftest import CS101, url


def picture(width=60, height=64):
    def part(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = b"".join(b"\0" + b"\x80\x10\x20\xff" * width for _ in range(height))
    return school_logo.SIGNATURE + part(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b"")


@pytest.fixture
def logo(monkeypatch, tmp_path):
    """logo(content, is_on) saves a file, or none, and turns the setting on or off."""
    def change(content=picture(), is_on=True):
        path = tmp_path / "msu-iit-logo.png"
        path.unlink(missing_ok=True)
        if content is not None:
            path.write_bytes(content)
        monkeypatch.setattr(school_logo, "LOGO_FILE", path)
        monkeypatch.setattr(config, "SHOW_SCHOOL_LOGO", is_on)
    return change


OFF = [("turned off", (picture(), False)), ("missing", (None, True)), ("empty", (b"", True)), ("not a picture", (b"<svg/>" * 20, True)), ("cut off", (picture()[:-20], True))]
WITHOUT = pytest.mark.parametrize("state", [state for _, state in OFF], ids=[name for name, _ in OFF])


# ---- The screens

def test_the_screens_can_show_it_without_signing_in(anonymous, logo):
    logo()
    found = anonymous.get("/api/school-logo").json["logo"]
    assert (found["width"], found["height"], found["alt"]) == (60, 64, "Seal of MSU-IIT")
    response = anonymous.get(found["url"])
    assert response.data == picture() and response.mimetype == "image/png"  # exactly the file
    # Another file gets another address, so no browser keeps the old one
    logo(picture(30, 32))
    assert anonymous.get("/api/school-logo").json["logo"]["url"] != found["url"]
    assert anonymous.get(found["url"]).status_code == 404


@WITHOUT
def test_the_screens_get_none(anonymous, logo, state):
    logo()
    address = anonymous.get("/api/school-logo").json["logo"]["url"]
    logo(*state)
    assert anonymous.get("/api/school-logo").json == {"logo": None}
    assert anonymous.get(address).status_code == 404


# ---- Excel

@pytest.fixture
def scored(teacher):
    execute_query("INSERT INTO grade_categories (class_id, name, weight, display_order) VALUES (1, 'Quizzes', 1, 1)")
    add_quizzes(1, 4)
    return teacher


def add_quizzes(first, last):
    execute_query("INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id) SELECT 1, 'Quiz ' || g, 'x', 'Quiz', '2026-10-01', 10, c.id "
                  "FROM generate_series(%s, %s) g, grade_categories c WHERE c.class_id = 1", (first, last))


def export(client):
    content = client.get(url(CS101, "export")).data
    return load_workbook(BytesIO(content)), zipfile.ZipFile(BytesIO(content))


def table_of(sheet):
    """What is below the top, and how high every row is."""
    values = [[cell.value for cell in row] for row in sheet.iter_rows(min_row=4)]
    return values, {row: found.height for row, found in sheet.row_dimensions.items()}, sheet.print_title_rows, sheet.print_area


@pytest.mark.parametrize("quizzes", [4, 9, 40], ids=["narrow", "medium", "several pages wide"])
def test_the_excel_table_stays_in_its_place(scored, logo, quizzes):
    if quizzes > 4:
        add_quizzes(5, quizzes)
    logo(is_on=False)
    before = export(scored)[0]["Class record"]
    logo()
    book, file = export(scored)
    after = book["Class record"]
    assert table_of(after) == table_of(before)
    assert [after.cell(row, 1).value for row in (1, 2, 3)] == [None] * 3
    assert [after.cell(row, 2).value for row in (1, 2, 3)] == [before.cell(row, 1).value for row in (1, 2, 3)]
    # In the first cell, inside the first column and above the table, with its own shape
    drawing = file.read("xl/drawings/drawing1.xml").decode()
    assert drawing.count("<xdr:pic>") == 1 and 'descr="Seal of MSU-IIT"' in drawing
    start, end = ({key: int(value) for key, value in re.findall(r"<xdr:(\w+)>(\d+)<", corner)} for corner in re.findall(r"<xdr:(?:from|to)>.*?</xdr:(?:from|to)>", drawing))
    assert (start["col"], start["row"], end["col"]) == (0, 0, 0) and start["colOff"] > 0 and start["rowOff"] > 0 and end["row"] <= 2
    widths, heights = after.column_dimensions["A"].width * 7 + 5, [(after.row_dimensions[row].height or 15) * 4 / 3 for row in (1, 2, 3)]
    height = (sum(heights[:end["row"]]) + end["rowOff"] / 9525) - start["rowOff"] / 9525
    width = (end["colOff"] - start["colOff"]) / 9525
    assert width / height == pytest.approx(60 / 64, abs=0.03) and width < widths


def test_a_wide_table_has_it_in_the_header_of_every_page(scored, logo):
    add_quizzes(5, 40)
    logo()
    _, file = export(scored)
    header = re.search("<oddHeader>(.*?)</oddHeader>", file.read("xl/worksheets/sheet1.xml").decode(), re.DOTALL)[1]
    assert header.startswith("&amp;L&amp;G&amp;C") and "CS101 CS3" in header and "2026" in header
    drawing = file.read("xl/drawings/vmlDrawing1.vml").decode()
    width, height = (float(re.search(rf"[;']{side}:([\d.]+)pt", drawing)[1]) for side in ("width", "height"))
    assert height == pytest.approx(0.55 * 72, abs=0.8) and width / height == pytest.approx(60 / 64, abs=0.03)


def test_the_pixels_never_change():
    original = school_logo.Logo(picture(), 60, 64, "x")
    copy = school_logo.with_print_size(original, 0.5)
    parts = lambda content: re.search(rb"IDAT.*", content, re.DOTALL)[0]  # noqa: E731
    assert parts(copy) == parts(original.content) and copy[:33] == original.content[:33]


@WITHOUT
def test_excel_without_it(scored, logo, state):
    logo(*state)
    book, file = export(scored)
    assert not any("media" in name for name in file.namelist())
    assert book["Class record"].cell(1, 1).value.startswith("CS101 CS3")
    assert FULL_NAME in [cell.value for row in book["Summary"].iter_rows() for cell in row]
    assert FULL_NAME.split()[0] in book["Class record"].oddFooter.left.text


# ---- Emails. Nothing is really sent

HTML = "<table><tr><!--school-logo--><td>Hi</td></tr></table>"


@pytest.fixture
def outbox(monkeypatch):
    sent = {"single": [], "batch": []}
    monkeypatch.setattr(email_service.resend.Emails, "send", sent["single"].append)
    monkeypatch.setattr(email_service.resend.Batch, "send", sent["batch"].append)
    monkeypatch.setattr(email_service.time, "sleep", lambda seconds: None)
    return sent


def send(client, copies=None):
    if copies is None:
        return client.post("/api/emails", json={"to": "ana@example.com", "subject": "Grades", "html_content": HTML})
    return client.post("/api/emails/batch", json={"emails": [{"to": "ana@example.com", "subject": "Grades", "html": HTML}] * copies})


@pytest.mark.parametrize("copies", [None, 1])
def test_one_email_has_the_logo_in_it(teacher, logo, outbox, copies):
    logo()
    assert send(teacher, copies).status_code == 200
    [email], batch = outbox["single"], outbox["batch"]
    [file] = email["attachments"]
    assert batch == [] and base64.b64decode(file["content"]) == picture() and file["content_id"] == "school-logo"
    assert '<img src="cid:school-logo" width="30" height="32" alt="Seal of MSU-IIT"' in email["html"] and "<!--" not in email["html"]


def test_a_real_batch_can_not_have_it(teacher, logo, outbox):
    logo()
    assert send(teacher, 3).status_code == 200
    [emails] = outbox["batch"]
    assert [(email["html"], "attachments" in email) for email in emails] == [("<table><tr><td>Hi</td></tr></table>", False)] * 3


@WITHOUT
@pytest.mark.parametrize("copies", [None, 1, 2])
def test_emails_without_it(teacher, logo, outbox, state, copies):
    logo(*state)
    assert send(teacher, copies).status_code == 200
    emails = outbox["single"] if copies is None else outbox["batch"][0]
    assert len(emails) == (copies or 1)
    for email in emails:
        assert "attachments" not in email and email["html"] == "<table><tr><td>Hi</td></tr></table>"


@pytest.mark.parametrize("failures,status,calls", [(2, 200, 3), (9, 502, 4)])
def test_it_waits_if_emails_come_too_fast(teacher, logo, outbox, monkeypatch, failures, status, calls):
    logo()
    tried = []

    def busy(params):
        tried.append(params)
        if len(tried) <= failures:
            raise email_service.resend.exceptions.ResendError(429, "rate_limit_exceeded", "Too many requests", "")

    monkeypatch.setattr(email_service.resend.Emails, "send", busy)
    assert send(teacher).status_code == status and len(tried) == calls


def test_any_other_error_is_not_tried_again(teacher, logo, outbox, monkeypatch):
    """The email may have been sent, and nobody should get it twice."""
    logo()
    tried = []

    def fail(params):
        tried.append(params)
        raise email_service.resend.exceptions.ResendError(500, "application_error", "Something broke", "")

    monkeypatch.setattr(email_service.resend.Emails, "send", fail)
    assert send(teacher).status_code == 502 and len(tried) == 1
