"""
Nothing on a page may move when someone switches to another tab or view. These open the built screens in a real
browser, with a scrollbar that takes room like on Windows, and compare where things are. They are skipped
without the browser: see Test in docs/development.md.
"""
import time
from pathlib import Path
from threading import Thread

import pytest
from werkzeug.serving import make_server

from src.database import execute_query
from src.utils.sessions import start_session
from tests.conftest import ADMIN, CS101, CS102, TEACHER, one

playwright = pytest.importorskip("playwright.sync_api")
if not (Path(__file__).parent.parent / "src/client/dist/index.html").exists():
    pytest.skip("Run npm run build first", allow_module_level=True)

DESKTOP, WIDE, TABLET, PHONE = (1440, 900), (1920, 1080), (768, 1024), (390, 844)
SIZES = pytest.mark.parametrize("size", [DESKTOP, WIDE, TABLET, PHONE], ids=["desktop", "wide", "tablet", "phone"])
running = []  # the requests that the server is answering now
CONTENT_WIDTH = 1152  # of everything but the tables, see Centered in TabPage.jsx
CLASS_TABS = ("overview", "classwork", "people", "attendance", "grades", "outcomes")
ADMIN_TABS = ("teachers", "students", "courses", "programs", "settings", "log")

# The tabs with their width, and the edges and the top of what is below them
PLACES = """() => {
    const nav = document.querySelector('nav[aria-label="Class pages"], nav[aria-label="Admin pages"]'), page = nav.nextElementSibling, style = getComputedStyle(page), box = page.getBoundingClientRect();
    const top = nav.getBoundingClientRect();
    return { tabs: [top.x, top.y + scrollY, top.width], left: box.x + parseFloat(style.paddingLeft), right: box.right - parseFloat(style.paddingRight), top: box.y + scrollY + parseFloat(style.paddingTop) };
}"""


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as tool:
        # Without this, the browser of the tests has no scrollbars
        for options in ({"channel": "chrome"}, {"channel": "msedge"}, {}):
            try:
                found = tool.chromium.launch(ignore_default_args=["--hide-scrollbars"], **options)
            except playwright.Error:
                continue
            yield found
            found.close()
            return
        pytest.skip("There is no Chrome or Edge on this computer")


@pytest.fixture(scope="module")
def address():
    from run import server as app  # with the screens, which the other tests don't need

    def counted(environ, start_response):
        running.append(environ)
        try:
            return app(environ, start_response)
        finally:
            running.remove(environ)

    server = make_server("127.0.0.1", 0, counted, threaded=True)
    Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def open_page(browser, address):
    """open_page(user, size) is a page where this user is signed in. Nothing outside this computer is loaded."""
    opened = []

    def open_one(user, size):
        context = browser.new_context(viewport={"width": size[0], "height": size[1]}, base_url=address, reduced_motion="reduce")
        context.add_cookies([{"name": "auth_token", "value": start_session(user), "url": address}])
        context.set_default_timeout(15000)
        context.route(lambda url: not url.startswith(address), lambda route: route.abort())
        opened.append(context)
        return context.new_page()

    yield open_one
    for context in opened:
        context.close()
    # The next test empties the database, which can't happen during a request
    end = time.monotonic() + 10
    while running and time.monotonic() < end:
        time.sleep(0.02)


@pytest.fixture
def full_class():
    """CS101 has 30 students, 20 class days and 6 assessments, so its tables are wide and long. CS102 has one short page."""
    execute_query("""
        INSERT INTO students (student_number, first_name, last_name, year_level, program_id, email)
            SELECT '2098-' || lpad(n::text, 4, '0'), 'First' || n, 'Last' || n, 1, 1, 'n' || n || '@example.com' FROM generate_series(1, 29) n;
        INSERT INTO enrollments (class_id, student_id) SELECT 1, id FROM students WHERE student_number LIKE '2098%%';
        INSERT INTO enrollments (class_id, student_id) VALUES (2, 1);
        INSERT INTO outcomes (program_id, code, description, display_order) VALUES (1, 'PO1', 'Solve problems', 1);
        INSERT INTO learning_outcome_links SELECT 1, id FROM outcomes;
        INSERT INTO grade_categories (class_id, name, weight, display_order) VALUES (1, 'Quizzes', 1, 1), (2, 'Quizzes', 1, 1);
        INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id)
            SELECT 1, 'Quiz ' || n, 'x', 'Quiz', '2026-10-01', 10, (SELECT id FROM grade_categories WHERE class_id = 1) FROM generate_series(1, 6) n;
        INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id)
            SELECT 2, 'Quiz', 'x', 'Quiz', '2026-10-01', 10, id FROM grade_categories WHERE class_id = 2;
        INSERT INTO attendance_sessions (class_id, held_on) SELECT 1, date '2026-09-01' + n FROM generate_series(1, 20) n;
        INSERT INTO attendance_sessions (class_id, held_on) VALUES (2, '2026-09-01');
        INSERT INTO attendance_marks (session_id, enrollment_id, class_id, status) SELECT s.id, e.id, 1, 'present' FROM attendance_sessions s, enrollments e WHERE s.class_id = 1 AND e.class_id = 1
    """)
    assert one("SELECT count(*) FROM enrollments WHERE class_id = 1") == (30,)


def box(page, name, role="button"):
    found = page.get_by_role(role, name=name, exact=True).bounding_box()
    return {key: round(value, 2) for key, value in found.items()}


def assert_centered(found, edges):
    assert found["x"] - edges["left"] == pytest.approx(edges["right"] - found["x"] - found["width"], abs=0.6)


def places(page):
    page.wait_for_function("!document.querySelector('.animate-pulse')")
    return page.evaluate(PLACES)


@SIZES
def test_the_attendance_views_have_the_same_top_row_and_left_edge(full_class, open_page, size):
    for class_id in (CS101, CS102):
        page = open_page(TEACHER, size)
        page.goto(f"/classes/{class_id}/attendance")
        names = ("Take attendance", "Results", "Settings", "Add class day")

        def look():
            return [box(page, name) for name in names], places(page)

        page.get_by_role("button", name="Mark all present").wait_for()
        take = look()
        students = page.get_by_role("list", name="Students", exact=True).bounding_box()
        status = page.get_by_role("list", name="Totals of this day").locator("xpath=..").get_by_text("Saved").bounding_box()
        day = page.get_by_role("combobox", name="Class day", exact=True).bounding_box()
        search = page.get_by_role("searchbox", name="Search students").locator("xpath=..").bounding_box()
        mark = page.get_by_role("button", name="Mark all present").bounding_box()
        before, after = (page.get_by_role("button", name=name, exact=True).bounding_box() for name in ("Class day before", "Next class day"))
        page.get_by_role("button", name="Results", exact=True).click()
        page.get_by_role("table").wait_for()
        assert look() == take
        # The table has all the room, and goes to the edge of the screen on a phone
        table, edges = page.get_by_role("region", name="Attendance of every student").bounding_box(), take[1]
        assert (table["x"], table["x"] + table["width"]) == ((0, edges["tabs"][2]) if size == PHONE else (edges["left"], edges["right"]))
        # The list is as wide as the content of the other tabs. The date picker starts with it, and the save status ends with it
        assert_centered(students, edges)
        assert students["width"] == min(CONTENT_WIDTH, edges["right"] - edges["left"])
        # On a computer the day is on the left of one row, and search and Mark all present on the right. Smaller screens have more rows
        if size in (DESKTOP, WIDE):
            assert day["y"] + day["height"] / 2 == search["y"] + search["height"] / 2 and mark["x"] + mark["width"] == students["x"] + students["width"]
            assert after["x"] + after["width"] < search["x"] < mark["x"]
        else:
            assert search["x"] == students["x"] and search["y"] > day["y"] + day["height"]
        assert day["x"] == students["x"] and 0 <= students["x"] + students["width"] - status["x"] - status["width"] <= 20
        assert day["x"] + day["width"] <= before["x"] < before["x"] + before["width"] <= after["x"] <= before["x"] + before["width"] + 4  # both arrows, right of it
        page.get_by_role("button", name="Take attendance", exact=True).click()
        page.get_by_role("button", name="Mark all present").wait_for()
        assert look() == take


@SIZES
def test_the_grade_views_have_the_same_top_row_and_left_edge(full_class, open_page, size):
    page = open_page(TEACHER, size)
    page.goto(f"/classes/{CS101}/grades")
    page.get_by_role("grid").wait_for()
    views = page.get_by_role("group", name="View").get_by_role("button")
    found = []
    for number in (0, 1, 2, 0):
        views.nth(number).click()
        found.append((places(page), [views.nth(at).bounding_box() for at in range(3)]))
    assert found == [found[0]] * 4


@SIZES
@pytest.mark.parametrize("class_id", [CS101, CS102], ids=["long", "short"])
def test_every_tab_of_a_class_starts_in_the_same_place(full_class, open_page, size, class_id):
    page = open_page(TEACHER, size)
    page.goto(f"/classes/{class_id}/overview")
    found = {}
    for tab in CLASS_TABS:
        page.get_by_role("navigation", name="Class pages").get_by_role("link", name=tab.title()).click()
        page.wait_for_url(f"**/{tab}")
        found[tab] = places(page)
    assert found == dict.fromkeys(CLASS_TABS, found["overview"])


@SIZES
def test_every_admin_tab_starts_in_the_same_place(open_page, size):
    page = open_page(ADMIN, size)
    page.goto("/admin/teachers")
    found = {}
    for tab in ADMIN_TABS:
        page.locator(f"nav[aria-label='Admin pages'] a[href='/admin/{tab}']").click()
        page.wait_for_url(f"**/{tab}")
        found[tab] = places(page)
    assert found == dict.fromkeys(ADMIN_TABS, found["teachers"])


# What is in the middle on each tab, and the row with a search box and buttons that has to line up with it
CENTERED = (
    (TEACHER, f"/classes/{CS101}/overview", "h2", None), (TEACHER, f"/classes/{CS101}/people", "h2", None), (TEACHER, f"/classes/{CS101}/outcomes", "h2", None),
    (TEACHER, f"/classes/{CS101}/classwork", "h2", ("Search classwork", "Add assessment")), (ADMIN, "/admin/students", "h2", (None, "Import student list")),
    *((ADMIN, f"/admin/{tab}", "h2", None) for tab in ("teachers", "courses", "programs", "settings")), (ADMIN, "/admin/log", "p", None),
)


@SIZES
def test_no_tab_leaves_the_empty_space_on_one_side(full_class, open_page, size):
    pages = {user: open_page(user, size) for user in (TEACHER, ADMIN)}
    for user, path, first, top_row in CENTERED:
        page = pages[user]
        page.goto(path)
        page.locator("nav[aria-label='Class pages'], nav[aria-label='Admin pages']").wait_for()
        edges = places(page)
        content = page.locator("nav[aria-label='Class pages'] + div .max-w-6xl, nav[aria-label='Admin pages'] + div .max-w-6xl")
        content.locator(first).first.wait_for()
        found = content.bounding_box()
        assert_centered(found, edges)
        assert found["width"] == min(CONTENT_WIDTH, edges["right"] - edges["left"]), path
        if top_row:
            search, button = top_row
            assert box(page, button)["x"] + box(page, button)["width"] == pytest.approx(found["x"] + found["width"], abs=0.1) or size == PHONE
            assert not search or page.get_by_role("searchbox", name=search).locator("xpath=..").bounding_box()["x"] == found["x"]


@pytest.mark.parametrize("class_id", [CS101, CS102], ids=["with a scrollbar", "without a scrollbar"])
def test_opening_a_dialog_or_menu_does_not_move_the_page(full_class, open_page, class_id):
    page = open_page(TEACHER, (1440, 1400))
    page.goto(f"/classes/{class_id}/attendance")
    page.get_by_role("button", name="Mark all present").wait_for()
    assert page.evaluate("document.documentElement.scrollHeight > innerHeight") == (class_id == CS101)
    inside = "() => [...document.querySelectorAll('nav[aria-label=\"Class pages\"], [role=group][aria-label=View], main')].map(item => { const { x, width } = item.getBoundingClientRect(); return [x, width]; })"
    before = page.evaluate(inside)
    for opener, role in (("Add class day", "button"), ("Options for this class day", "button"), ("Class day", "combobox")):
        page.get_by_role(role, name=opener, exact=True).click()
        page.locator("[role=dialog], [role=menu], [role=listbox]").first.wait_for()
        assert page.evaluate(inside) == before, opener
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('[role=dialog], [role=menu], [role=listbox]')")
        assert page.evaluate(inside) == before, opener


def start_print(page, address, button="Print"):
    """Opens the paper of a tab without a print window. Returns its table."""
    page.goto(address)
    page.evaluate("() => { window.print = () => { window.isPrinting = true; }; }")
    page.get_by_role("button", name=button, exact=True).click()


def test_the_printed_attendance_repeats_its_notes_on_every_page(full_class, open_page):
    """It is on the Attendance tab. The browser repeats the head of a table on every page. Notes above or below the table are only on one."""
    execute_query("UPDATE enrollments SET joined_on = '2026-09-10' WHERE id = 5")
    page = open_page(TEACHER, DESKTOP)
    start_print(page, f"/classes/{CS101}/attendance?view=results")
    page.wait_for_function("window.isPrinting")
    table = page.locator("#print-page > table")
    head = table.locator("thead").text_content()
    for text in ("Attendance", "CS101 CS3, Programming", "20 class days", "Present counts 100%, Late 50% and Absent 0%", "Days before a student joined", "Not marked"):
        assert text in head
    assert table.locator("tbody tr").count() == 30 and "Joined Sep 10, 2026" in table.locator("tbody").text_content()


def test_the_report_of_grades_has_only_final_grades(full_class, open_page):
    """35 students are on one page, also with a long name. INC is not explained with a result so far."""
    execute_query("""
        INSERT INTO students (student_number, first_name, last_name, year_level, program_id, email)
            SELECT '2097-' || lpad(n::text, 4, '0'), 'Maria Concepcion Guadalupe', 'Villavicencio-Dela Cruz ' || n, 1, 1, 'm' || n || '@example.com' FROM generate_series(1, 5) n;
        INSERT INTO enrollments (class_id, student_id) SELECT 1, id FROM students WHERE student_number LIKE '2097%%';
        UPDATE scores SET score = 9 WHERE class_id = 1;
        UPDATE scores SET score = 1 WHERE class_id = 1 AND enrollment_id = 5;
        UPDATE scores SET score = NULL WHERE class_id = 1 AND enrollment_id IN (6, 7) AND assessment_id = (SELECT min(id) FROM assessments WHERE class_id = 1);
        UPDATE scores SET score = NULL WHERE class_id = 1 AND enrollment_id = 7
    """)
    page = open_page(TEACHER, DESKTOP)
    for size in ("A4", "Legal"):  # the report closes after every print
        start_print(page, f"/classes/{CS101}/grades")
        question = page.get_by_role("dialog")
        assert "2 students will have INC as the final grade, because 7 scores are missing." in question.text_content()
        assert question.get_by_role("checkbox").count() == 0  # attendance has a paper of its own
        question.get_by_role("button", name="Print anyway").click()
        page.wait_for_function("window.isPrinting")

        paper = page.locator("#print-page > table")
        assert "Report of Grades" in paper.locator("thead").text_content() and "so far" not in paper.text_content().lower()
        rows = [[cell.text_content() for cell in row.locator("td").all()] for row in page.locator("#print-page > table > tbody > tr:has(> td:nth-child(6))").all()]
        assert len(rows) == 35
        results = [tuple(row[3:]) for row in rows]
        assert (results.count(("90.00", "1.50", "Passed")), results.count(("10.00", "5.00", "Failed")), results.count(("", "INC", "Incomplete"))) == (32, 1, 2)
        assert page.pdf(format=size, prefer_css_page_size=True).count(b"/Type /Page\n") == 1, size


def test_an_email_button_far_down_the_table_works(full_class, open_page):
    """The table must not jump to the selected score, or the click is lost. The keyboard works too."""
    page = open_page(TEACHER, DESKTOP)
    page.goto(f"/classes/{CS101}/grades")
    buttons = page.get_by_role("grid").get_by_role("button")
    buttons.last.click()
    page.get_by_role("dialog").get_by_role("button", name="Cancel").click()
    buttons.nth(20).focus()
    page.keyboard.press("Enter")
    page.get_by_role("dialog").wait_for()


def test_the_overview_says_so_far_only_while_scores_are_missing(full_class, open_page):
    page = open_page(TEACHER, DESKTOP)
    for score, words in (("NULL", ("Passing so far", "Failing so far")), ("9", ("Passed", "Failed"))):
        execute_query(f"UPDATE scores SET score = 9 WHERE class_id = 1; UPDATE scores SET score = {score} WHERE (enrollment_id, assessment_id) = (20, 2)")
        page.goto(f"/classes/{CS101}/overview")
        names = page.get_by_role("region", name="Summary").locator("dt")
        names.first.wait_for()
        assert tuple(names.all_text_contents()[1:3]) == words
        assert page.get_by_text("Passing starts at 50%").count() == 1


def test_the_scores_can_be_reached_with_the_keyboard_alone(full_class, open_page):
    page = open_page(TEACHER, DESKTOP)
    page.goto(f"/classes/{CS101}/grades")
    page.get_by_role("grid").get_by_role("button").first.focus()
    assert page.locator("td[aria-selected=true]").count() == 0  # nothing looks selected before that
    page.keyboard.press("Tab")
    page.wait_for_function("document.activeElement.dataset.row === '0' && document.activeElement.ariaSelected === 'true'")
    before = one("SELECT count(*) FROM scores WHERE score = 7")[0]
    page.keyboard.press("ArrowRight")
    with page.expect_response("**/scores"):
        page.keyboard.type("7")
        page.keyboard.press("Enter")
    page.get_by_text("Saved", exact=True).wait_for()
    assert one("SELECT count(*) FROM scores WHERE score = 7")[0] == before + 1


def test_the_admin_tabs_show_which_one_is_open_on_a_phone(full_class, open_page):
    """A scroll bar would cover the line under it."""
    page = open_page(ADMIN, PHONE)
    page.goto("/admin/log")
    tabs = page.get_by_role("navigation", name="Admin pages")
    tabs.wait_for()
    assert tabs.evaluate("item => item.offsetHeight - item.clientHeight") <= 1  # only its border


def test_the_overview_opens_the_place_to_fix(full_class, open_page):
    execute_query("""
        UPDATE scores SET score = 9 WHERE class_id = 1;
        UPDATE scores SET score = NULL WHERE (enrollment_id, assessment_id) = (20, 2);
        UPDATE scores SET score = 0, needs_review = true WHERE (enrollment_id, assessment_id) = (21, 3);
        ALTER TABLE scores DISABLE TRIGGER USER;
        UPDATE scores SET score = 11 WHERE (enrollment_id, assessment_id) = (22, 6);
        ALTER TABLE scores ENABLE TRIGGER USER
    """)
    page = open_page(TEACHER, DESKTOP)
    for name, value in (("Quiz 2 1 score missing", ""), ("above the highest score", "11")):
        page.goto(f"/classes/{CS101}/overview")
        assert "First" not in page.locator("main").text_content()  # no names
        page.get_by_role("link", name=name).click()
        page.wait_for_function("value => document.activeElement.tagName === 'INPUT' && document.activeElement.value === value", arg=value)
        assert page.url.endswith(f"/classes/{CS101}/grades")  # a refresh does not open it again
    page.go_back()
    page.get_by_role("link", name="old zero").click()
    page.get_by_role("dialog", name="Review old zeros").wait_for()


def test_the_overview_has_one_edit_button_per_section(full_class, open_page):
    page = open_page(TEACHER, DESKTOP)
    page.goto(f"/classes/{CS101}/overview")
    page.get_by_role("heading", name="Set up this class").wait_for()  # nothing is scored
    edits = page.locator("section").get_by_role("button", name="Edit")
    assert [button.get_attribute("aria-label") for button in edits.all()] == ["Edit learning outcome targets", "Edit grade categories", "Edit grading scale"]
    edits.first.click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Class target").fill("70")
    dialog.get_by_label("Own target of LO1").fill("85")
    dialog.get_by_role("button", name="Save targets").click()
    page.get_by_text("The class target is 70%.").wait_for()
    assert one("SELECT outcome_target, (SELECT target FROM learning_outcomes WHERE id = 1) FROM classes WHERE id = 1") == (70, 85)


def test_the_overview_shows_three_things_to_fix_first(full_class, open_page):
    execute_query("""
        UPDATE grade_categories SET weight = 0.9 WHERE class_id = 1;
        UPDATE scores SET score = 9 WHERE class_id = 1;
        UPDATE scores SET score = NULL WHERE enrollment_id = 20 AND assessment_id < 5;
        UPDATE scores SET score = 0, needs_review = true WHERE (enrollment_id, assessment_id) = (21, 3)
    """)
    for size in (PHONE, DESKTOP):
        page = open_page(TEACHER, size)
        page.goto(f"/classes/{CS101}/overview")
        page.get_by_role("button", name="Show 4 more", exact=True).focus()  # 7 in all
        lines = page.locator("section", has_text="Needs attention").first.get_by_role("link")
        assert [line.locator("strong").text_content() for line in lines.all()] == ["Weights add up to 90%, not 100%", "1 old zero to review", "Quiz 1"]
        page.keyboard.press("Enter")
        assert lines.count() == 7 and lines.last.locator("strong").text_content() == "LO1 has no assessment that counts"
        assert lines.nth(3).evaluate("line => line === document.activeElement")  # the keyboard goes on with the first new line


def marks_on(session_id):
    return one("SELECT count(*) FROM attendance_marks WHERE session_id = %s AND status = 'present'", (session_id,))[0]


def test_undo_is_only_there_for_the_day_on_the_screen(full_class, open_page):
    execute_query("DELETE FROM attendance_marks WHERE session_id IN (19, 20) AND enrollment_id > 2")
    page = open_page(TEACHER, DESKTOP)
    page.goto(f"/classes/{CS101}/attendance?day=20")
    undo, mark, saved = page.get_by_role("button", name="Undo"), page.get_by_role("button", name="Mark all present"), page.get_by_text("Saved", exact=True)

    def mark_all():
        mark.click()
        undo.wait_for()
        saved.wait_for()

    for leave in (
        lambda: page.get_by_role("button", name="Class day before", exact=True).click(), lambda: page.get_by_role("button", name="Results", exact=True).click(),
        lambda: page.get_by_role("link", name="Grades", exact=True).click(), lambda: page.get_by_role("link", name="Home", exact=True).click(),
    ):
        execute_query("DELETE FROM attendance_marks WHERE session_id = 20 AND enrollment_id > 2")
        page.goto(f"/classes/{CS101}/attendance?day=20")
        mark_all()
        leave()
        undo.wait_for(state="detached")
        assert marks_on(20) == 30 and marks_on(19) == 2

    # The one of another day only changes that day
    page.goto(f"/classes/{CS101}/attendance?day=19")
    mark_all()
    undo.click()
    page.get_by_text("Not marked 28").wait_for()
    saved.wait_for()
    assert (marks_on(19), marks_on(20)) == (2, 30)


def test_undo_of_scores_goes_with_the_grades_tab(full_class, open_page):
    page = open_page(TEACHER, DESKTOP)
    undo = page.get_by_role("button", name="Undo")

    def paste():
        page.goto(f"/classes/{CS101}/grades")
        page.locator("[data-row='0'][data-col='0']").click()
        page.keyboard.press("Escape")
        page.evaluate("""() => {
            const data = new DataTransfer();
            data.setData("text/plain", "7\\n8");
            document.activeElement.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
        }""")
        undo.wait_for()
        page.get_by_text("Saved", exact=True).wait_for()

    paste()
    assert one("SELECT count(*) FROM scores WHERE score IS NOT NULL") == (2,)
    undo.click()
    page.wait_for_timeout(300)
    page.get_by_text("Saved", exact=True).wait_for()
    assert one("SELECT count(*) FROM scores WHERE score IS NOT NULL") == (0,)
    paste()
    page.get_by_role("link", name="Classwork", exact=True).click()
    undo.wait_for(state="detached")
    assert one("SELECT count(*) FROM scores WHERE score IS NOT NULL") == (2,)


@pytest.mark.parametrize("tab,change,sent_to", [
    ("grades", lambda page: (page.locator("[data-row='0'][data-col='0']").click(), page.keyboard.type("5"), page.keyboard.press("Enter")), "**/scores"),
    ("attendance", lambda page: page.get_by_role("list", name="Students", exact=True).get_by_text("Absent", exact=True).first.click(), "**/marks"),
    ("outcomes", lambda page: page.get_by_role("checkbox", name="Link LO1 to PO1").click(), "**/links/*"),
], ids=["grades", "attendance", "outcomes"])
def test_the_save_status_is_the_same_everywhere(full_class, open_page, tab, change, sent_to):
    page = open_page(TEACHER, DESKTOP)
    status = page.get_by_role("status").filter(has_text="av")
    page.goto(f"/classes/{CS101}/{tab}")
    page.get_by_text("Saved", exact=True).wait_for()
    look = lambda: status.locator("xpath=..").evaluate("pill => { const { backgroundColor, color, borderRadius, height } = getComputedStyle(pill); return [backgroundColor, color, borderRadius, height]; }")  # noqa: E731
    assert look()[:2] == ["rgb(231, 244, 236)", "rgb(27, 110, 60)"] and look()[3] == "44px"
    page.route(sent_to, lambda route: route.abort() if route.request.method == "PUT" else route.fallback())
    change(page)
    status.filter(has_text="Not saved").wait_for()
    page.wait_for_timeout(100)
    assert look()[:2] == ["rgb(253, 234, 234)", "rgb(179, 19, 31)"]
    page.unroute(sent_to)
    page.get_by_role("button", name="Retry", exact=True).click()
    page.get_by_text("Saved", exact=True).wait_for()
    saved = {"grades": "SELECT score FROM scores WHERE score IS NOT NULL", "attendance": "SELECT status FROM attendance_marks WHERE status = 'absent'",
             "outcomes": "SELECT count(*) FROM learning_outcome_links"}[tab]
    assert one(saved) == {"grades": (5,), "attendance": ("absent",), "outcomes": (0,)}[tab]


def test_a_category_that_is_one_assessment_is_shown_once(full_class, open_page):
    execute_query("""
        UPDATE grade_categories SET weight = 0.6 WHERE class_id = 1;
        INSERT INTO grade_categories (class_id, name, weight, display_order) VALUES (1, 'final exam', 0.3, 2), (1, 'Laboratory reports of the whole year', 0.1, 3);
        INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id)
            SELECT 1, CASE WHEN weight = 0.3 THEN 'Final Exam' ELSE 'Lab' END, 'x', 'Exam', '2026-10-02', 50, id FROM grade_categories WHERE class_id = 1 AND weight < 0.5
    """)
    page = open_page(TEACHER, WIDE)
    page.goto(f"/classes/{CS101}/grades")
    page.get_by_role("grid").wait_for()
    headings = [" ".join(heading.text_content().split()) for heading in page.get_by_role("grid").get_by_role("columnheader").all()]
    assert [heading for heading in headings if "xam" in heading] == ["Final Examout of 5030%"]
    assert any(heading.startswith("Laboratory reports of the whole year") for heading in headings)
    # Every column of scores still has one heading above it, in the same order
    titles = page.locator("thead [scope=col]").evaluate_all("cells => cells.map(cell => [cell.getBoundingClientRect().x, cell.textContent]).sort((a, b) => a[0] - b[0]).map(([, text]) => text)")
    assert [title[:6] for title in titles] == ["Studen", *(f"Quiz {number}" for number in range(1, 7)), "Final ", "Labout", "Percen", "Final "]
    page = open_page(TEACHER, DESKTOP)
    page.goto(f"/classes/{CS101}/grades")
    page.get_by_role("grid").wait_for()
    # A name that is cut off shows on keyboard focus, beside the columns that stay in place
    name = page.get_by_text("Laboratory reports of the whole year", exact=True).first
    name.focus()
    page.get_by_role("tooltip").wait_for()
    shown = name.bounding_box()
    assert shown["x"] + shown["width"] <= page.get_by_role("columnheader", name="Percentage").bounding_box()["x"] + 1


def test_a_general_education_course_shows_its_own_outcomes_first(full_class, open_page):
    execute_query("UPDATE courses SET is_ge = true WHERE id = 1")
    page = open_page(TEACHER, DESKTOP)
    page.goto(f"/classes/{CS101}/outcomes")
    page.get_by_role("heading", name="Link to general education outcomes").wait_for()
    # The link to PO1 is still there, and still counts
    text = page.locator("main").text_content()
    assert text.index("General education has no outcomes yet.") < text.index("Program outcomes (optional)")
    assert page.get_by_role("checkbox", name="Link LO1 to PO1").is_checked() and one("SELECT count(*) FROM learning_outcome_links") == (1,)

    execute_query("INSERT INTO outcomes (code, description, display_order) VALUES ('GE1', 'Communicate', 1)")
    page.reload()
    page.get_by_text("LO1 has no general education outcome.").wait_for()
    assert [box.get_attribute("aria-label") for box in page.get_by_role("checkbox").all()] == ["Link LO1 to GE1", "Link LO1 to PO1"]
    page.get_by_role("checkbox", name="Link LO1 to GE1").check()
    page.get_by_text("LO1 has no general education outcome.").wait_for(state="detached")
    page.get_by_text("Saved", exact=True).wait_for()
    assert one("SELECT count(*) FROM learning_outcome_links") == (2,)


def test_other_courses_keep_their_title(full_class, open_page):
    page = open_page(TEACHER, DESKTOP)
    page.goto(f"/classes/{CS101}/outcomes")
    page.get_by_role("heading", name="Link to program outcomes").wait_for()
    assert "optional)" not in page.locator("main").text_content()


def test_the_warnings_above_the_scores_are_one_line(full_class, open_page):
    execute_query("""
        UPDATE grade_categories SET weight = 0.9 WHERE class_id = 1;
        UPDATE scores SET score = 9 WHERE class_id = 1;
        UPDATE scores SET score = 0, needs_review = true WHERE (enrollment_id, assessment_id) = (21, 3);
        ALTER TABLE scores DISABLE TRIGGER USER;
        UPDATE scores SET score = 11 WHERE (enrollment_id, assessment_id) = (22, 6);
        ALTER TABLE scores ENABLE TRIGGER USER
    """)
    for size in (PHONE, DESKTOP):
        page = open_page(TEACHER, size)
        page.goto(f"/classes/{CS101}/grades")
        warnings = page.get_by_role("region", name="Needs attention")
        warnings.get_by_text("3 things need attention", exact=True).wait_for()
        assert warnings.bounding_box()["height"] <= 60 and warnings.locator("a:visible, button:visible").count() == 1
        show = warnings.get_by_role("button", name="Show")
        show.focus()
        page.keyboard.press("Enter")
        assert [row.text_content() for row in warnings.locator("li > *").all()] == [
            "Weights add up to 90%, not 100%Final percentages are too low until this is fixed.Edit categories",
            "1 score is above the highest scoreFirst21 Last21 (Quiz 6: 11 out of 10).Correct",
            "1 old zero to reviewIt may be a missing score, and counts as 0 for now.Review",
        ]
        assert warnings.get_by_role("button", name="Hide").get_attribute("aria-expanded") == "true"
        look = "row => { const { backgroundColor, minHeight, padding, fontSize } = getComputedStyle(row); return [backgroundColor, minHeight, padding, fontSize]; }"
        rows = [warnings.locator("li > *").nth(index).evaluate(look) for index in range(3)]
        page.goto(f"/classes/{CS101}/overview")
        overview = page.locator("section", has_text="Needs attention").first.get_by_role("link")
        # The same titles in the same order, and they look the same
        assert [overview.nth(index).locator("strong").text_content() for index in range(3)] == ["Weights add up to 90%, not 100%", "1 score is above the highest score", "1 old zero to review"]
        assert rows == [overview.nth(index).evaluate(look) for index in range(3)] and "First21" not in page.locator("main").text_content()
        page.goto(f"/classes/{CS101}/grades")
        warnings.get_by_role("button", name="Show").click()
    row = warnings.get_by_role("button", name="Correct").bounding_box()
    page.mouse.click(row["x"] + row["width"] / 2, row["y"] + 4)  # anywhere in the row
    page.wait_for_function("document.activeElement.value === '11'")
    # A score that is corrected leaves the list right away
    page.keyboard.type("10")
    page.keyboard.press("Enter")
    warnings.get_by_text("2 things need attention", exact=True).wait_for()
    page.keyboard.press("Escape")
    warnings.get_by_role("button", name="Review").click()
    page.get_by_role("dialog", name="Review old zeros").get_by_role("button", name="Keep 0 for First20 Last20, Quiz 3").click()
    page.get_by_text("Every old zero is reviewed.").wait_for()
    page.get_by_role("button", name="Done").click()
    # One warning is one line with its own button
    warnings.get_by_role("link", name="Weights add up to 90%, not 100%").wait_for()
    assert warnings.bounding_box()["height"] <= 60 and warnings.get_by_role("button", name="Show").count() == 0
    warnings.get_by_role("link", name="Edit categories").focus()
    page.keyboard.press("Enter")
    page.wait_for_url(f"**/classes/{CS101}/categories")


def test_grades_without_a_warning_have_no_line(full_class, open_page):
    page = open_page(TEACHER, DESKTOP)
    page.goto(f"/classes/{CS101}/grades")
    page.get_by_role("grid").wait_for()
    assert page.get_by_role("region", name="Needs attention").count() == 0


def test_a_long_name_does_not_push_the_scores_away(full_class, open_page):
    execute_query("UPDATE students SET last_name = 'Villavicencio-Dela Cruz', first_name = 'Maria Guadalupe' WHERE id = (SELECT student_id FROM enrollments WHERE id = 5)")
    for size, width in (((1280, 720), 208), (DESKTOP, 208), (TABLET, 240), (PHONE, 136)):
        page = open_page(TEACHER, size)
        page.goto(f"/classes/{CS101}/grades")
        assert page.get_by_role("columnheader", name="Student").bounding_box()["width"] == pytest.approx(width, abs=1)
        name = page.get_by_text("Villavicencio-Dela Cruz, Maria Guadalupe", exact=True)
        assert name.evaluate("name => name.scrollHeight <= name.clientHeight + 1 && name.scrollWidth <= name.clientWidth")  # all of it can be read


def test_nothing_shows_between_the_last_columns(full_class, open_page):
    """Scores scroll under Percentage and Final grade. What is painted there must stay the same."""
    page = open_page(TEACHER, (1100, 900))
    page.goto(f"/classes/{CS101}/grades")
    heading = page.get_by_role("columnheader", name="Final grade")
    heading.wait_for()
    page.evaluate("document.fonts.ready")
    box = heading.bounding_box()
    for x in (box["x"] - 8, box["x"] + box["width"] - 14):
        clip = dict(x=x, y=box["y"] + 4, width=10, height=box["height"] + 150)
        pictures = set()
        for left in range(0, 300, 37):
            page.get_by_role("grid").evaluate("(grid, left) => { grid.parentElement.scrollLeft = left; }", left)
            page.wait_for_timeout(50)
            pictures.add(page.screenshot(clip=clip))
        assert len(pictures) == 1
