"""
Releases a tested branch on this computer. A copy of this file is in the folder release/, together with
the new screens and commit.txt. Start it in the project folder, or with START-RELEASE.cmd:

    .venv\\Scripts\\python release\\release.py

It stops the app, backs up the database, updates the code, and the database if a release needs it, and
checks everything. While it checks, the app only runs on a port that no browser tab knows, so nobody can
use it by accident. The normal address opens after the last check. If anything fails, it puts the
database, code and screens back. It never pushes.

What belongs to one release is in the first part of this file.
"""
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import traceback
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

# ---- This release

BRANCH = "excel-export"
MIGRATIONS = {}  # name of the file: a query that is true when it is done. This release does not change the database
# What the migrations add. Everything else in the database has to stay exactly the same
NEW_TABLES = ()
NEW_COLUMNS = {}
# New Python packages: {what the code imports: name and version}. Their files are in release/packages
PACKAGES = {"xlsxwriter": "xlsxwriter==3.3.7"}

# ---- For every release

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release"
DIST = ROOT / "src" / "client" / "dist"
WINDOWS = os.name == "nt"
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUPS = Path.home() / "class-record-backups" / STAMP
PORT = 5000
HAS_RULE = "SELECT count(*) = 1 FROM pg_constraint WHERE connamespace = 'public'::regnamespace AND conname = '{}'"
HAS_COLUMN = "SELECT count(*) = 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = '{}' AND column_name = '{}'"
EARLIER_MIGRATIONS = {
    "017_score_links to 020_fix_students": HAS_RULE.format("students_names_check"),
    "021_departments": "SELECT to_regclass('public.departments') IS NOT NULL",
    "022_programs_and_outcomes": "SELECT to_regclass('public.outcomes') IS NOT NULL",
    "023_students": HAS_COLUMN.format("students", "student_number"),
    "024_terms_and_courses": "SELECT to_regclass('public.courses') IS NOT NULL",
    "025_classes": "SELECT to_regclass('public.classes') IS NOT NULL",
    "026_enrollments_and_scores": "SELECT to_regclass('public.scores') IS NOT NULL",
    "027_consistent_names": "SELECT to_regclass('public.login_sessions') IS NOT NULL",
    "028_remove_replaced_tables": "SELECT to_regclass('public.scores') IS NOT NULL AND to_regnamespace('replaced') IS NULL",
    "029_catalog": HAS_COLUMN.format("programs", "source"),
    "030_grade_categories": "SELECT to_regclass('public.grade_categories') IS NOT NULL",
}
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")  # old Windows consoles can't show every letter
log_files = []  # open while a release runs


def say(text=""):
    print(text, flush=True)
    for file in log_files:
        file.write(text + "\n")
        file.flush()


class Stop(Exception):
    """A step failed, with a reason that can be shown."""


def step(title):
    say(f"\n=== {title}")


try:
    import psycopg2
    from dotenv import dotenv_values
except ImportError:
    say("Start this with the Python of the project: .venv\\Scripts\\python release\\release.py")
    sys.exit(1)

settings = dotenv_values(ROOT / ".env")
DATABASE = settings.get("DATABASE") or ""
CONNECT = {"host": settings.get("HOST") or "localhost", "user": settings.get("DB_USER") or "postgres", "password": settings.get("PASSWORD")}
# Windows variables could point the app at another database, so only .env counts
app_env = {k: v for k, v in os.environ.items() if k not in settings} | {"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
pg_env = os.environ | {
    "PGHOST": CONNECT["host"], "PGUSER": CONNECT["user"], "PGPASSWORD": CONNECT["password"] or "",
    "PGOPTIONS": "-c lock_timeout=20000", "PGCLIENTENCODING": "UTF8",
}


def run(*command, env=None, text=None, check=True):
    done = subprocess.run(
        [str(part) for part in command], cwd=ROOT, env=env, input=text, stdin=None if text else subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
    )
    if check and done.returncode:
        raise Stop(f"{Path(str(command[0])).stem} {command[1] if len(command) > 1 else ''} failed:\n{done.stdout.strip()}")
    return done.stdout.strip()


def git(*args, check=True):
    return run("git", *args, check=check)


def connect(database):
    db = psycopg2.connect(**CONNECT, dbname=database, connect_timeout=10)
    db.autocommit = True
    return db


def query(sql, params=(), database=None):
    db = connect(database or DATABASE)
    try:
        with db.cursor() as cursor:
            cursor.execute(sql, params or None)  # with an empty list, a % in the query would be an error
            return cursor.fetchall() if cursor.description else []
    finally:
        db.close()


# ---- Comparing all data

def table_names(database=None):
    """Every table that existed before this release. Logins are left out, because they come and go."""
    names = query("SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'login_sessions' ORDER BY 1", database=database)
    return [name for name, in names if name not in NEW_TABLES]


def rows_of(table):
    """The query for every row of a table as JSON, without the columns that this release adds."""
    return f'SELECT to_jsonb(t) - %s::text[] AS row FROM public."{table}" t'


def summary(database=None):
    """How many rows every table has, and a fingerprint of everything in them."""
    return {
        name: query(f"SELECT count(*), md5(string_agg(row::text, '|' ORDER BY row::text)) FROM ({rows_of(name)}) AS rows", (NEW_COLUMNS.get(name, []),), database)[0]
        for name in table_names(database)
    }


def count_rows(number):
    return f"{number} {'row' if number == 1 else 'rows'}"


def compare(before, after, old_database=None, new_database=None):
    """
    What is different between two summaries, one line per table, or an empty list. With the names of both
    databases, it also says which columns changed. Values are never shown, because the result is saved in a file.
    """
    lines = []
    for name in sorted(set(before) | set(after)):
        if before.get(name) == after.get(name):
            continue
        if name not in after or name not in before:
            lines.append(f"{name}: the table {'is gone' if name not in after else 'is new'}")
            continue
        line = f"{name}: {count_rows(before[name][0])} before, {after[name][0]} now"
        if old_database and new_database:
            line += ". " + describe_changes(name, old_database, new_database)
        lines.append(line)
    return lines


def describe_changes(table, old_database, new_database):
    """How many rows of a table were added, removed and changed, and the names of the changed columns."""
    key = [column for column, in query(
        "SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) WHERE i.indrelid = %s::regclass AND i.indisprimary",
        (f'public."{table}"',), new_database)]
    texts = [Counter(text for text, in query(f"SELECT row::text FROM ({rows_of(table)}) AS rows", (NEW_COLUMNS.get(table, []),), database)) for database in (old_database, new_database)]
    # Without a key, a changed row is one that went and one that came
    old, new = (
        {tuple(row[column] for column in key) if key else number: row for number, row in enumerate(map(json.loads, (mine - other).elements()))}
        for mine, other in (texts, texts[::-1])
    )
    changed = old.keys() & new.keys() if key else set()
    parts = [f"{count_rows(len(rows))} {what}" for rows, what in ((new.keys() - changed, "added"), (old.keys() - changed, "removed")) if rows]
    if changed:
        columns = sorted({column for item in changed for column in new[item].keys() | old[item].keys() if old[item].get(column) != new[item].get(column)})
        parts.append(f"Changed in {count_rows(len(changed))}: {', '.join(columns)}")
    return "; ".join(parts)


def structure(database=None):
    """Every column, rule, index, function and trigger, without the numbers that PostgreSQL gives removed columns."""
    test = (ROOT / "tests" / "test_schema.py").read_text(encoding="utf-8")
    sql = "SELECT * FROM (" + test.split('EVERYTHING = """')[1].split('"""')[0] + ") AS everything"
    # PostgreSQL writes the same list in a rule in two ways, depending on whether the database was ever restored
    plain = lambda text: re.sub(r"::(character varying|text)(\[\])?|[()]", "", text or "")
    return {(kind, table, name, plain(text)) for kind, table, name, text in query(sql, database=database)}


READ = """
from src.grades.class_grades import all_classes, fetch_dicts, read_grades
from src.grades.model import get_outcome_results
from src.outcomes.class_outcomes import get_class_outcomes
with db_cursor() as cursor:
    cursor.execute('SET TRANSACTION READ ONLY')
    numbers = {row['id']: row['student_number'] for row in fetch_dicts(cursor, 'SELECT id, student_number FROM students')}
    for item in all_classes(cursor):
        outcomes = get_outcome_results(item['id'])
        key = '/'.join((item['course_code'].upper(), item['section_code'], item['academic_year'], str(item['semester'])))
        found[key] = [
            {numbers[student]: [str(value) for value in result.grade] for student, result in read_grades(cursor, item['id']).items()},
            {row['student_number']: row['clo_info'] for row in outcomes['data']}, get_class_outcomes(item['id'])['programs'],
            # The old code has no result of the class here, because the page calculated it
            {outcome['code']: {'target': outcome['target'], 'result': outcome.get('result')} for outcome in outcomes['learning_outcomes']},
        ]
"""


def expected_outcomes(item):
    """
    What the result of the class for every LO was and has to become, from the results of the students
    before the release: {LO: (old text, new text, new result)}. Only who is counted may change: before, every
    student of the class, and now only the ones with a result, like for program outcomes.
    """
    percent = lambda part, all_: str((Decimal(part * 100) / all_).quantize(Decimal("0.01"), ROUND_HALF_UP))
    expected = {}
    for code, outcome in item[3].items():
        found = [row["average_normalized"] for student in item[1].values() for row in student if str(row["learning_outcome_code"]) == str(code) and row["average_normalized"] is not None]
        if not found:
            expected[code] = ("not enough data", "not enough data", None)
            continue
        reached, enrolled = sum(result >= outcome["target"] for result in found), len(item[1])
        average = str(Decimal(math.fsum(found) / len(found)).quantize(Decimal("0.01"), ROUND_HALF_UP))
        result = {"students": len(found), "reached": reached, "attainment": percent(reached, len(found)), "average": average}
        expected[code] = (f"{percent(reached, enrolled)}% ({reached} of {enrolled})", f"{result['attainment']}% ({reached} of {len(found)} with a result)", result)
    return expected


def compare_results(before, after):
    """
    (allowed, unexpected): what is different in the results of all classes, one line each. Only "Reached the
    target" of an LO may change, and only to exactly what expected_outcomes says.
    """
    allowed, unexpected = [], [f"{name}: the class is {'new' if name in after else 'gone'}" for name in sorted(before.keys() ^ after.keys())]
    for name in sorted(before.keys() & after.keys()):
        old, new = before[name], after[name]
        for title, was, now in (("final grades", old[0], new[0]), ("results per student", old[1], new[1]), ("program outcomes", old[2], new[2]),
                                ("targets", {code: item["target"] for code, item in old[3].items()}, {code: item["target"] for code, item in new[3].items()})):
            if was != now:
                unexpected.append(f"{name}: {title} are different")
        for code, (was, now, result) in expected_outcomes(old).items():
            if new[3].get(code, {}).get("result") != result:
                unexpected.append(f"{name}, LO{code}: the result is not {now}")
            elif was.split("%")[0] != now.split("%")[0] or result and result["students"] != len(old[1]):
                allowed.append(f"{name}, LO{code}: {was} becomes {now}")
    return allowed, unexpected


def read_results():
    """
    The final grade and the outcome results of every student in every class, with the code and database
    of now. Program outcomes without a link have no result, and are left out. Reads only.
    """
    code = (
        "import json\n"
        "from decimal import Decimal\n"
        "from src.database import db_cursor\n"
        "as_number = lambda value: float(value) if isinstance(value, Decimal) else str(value)\n"
        "found = {}\n" + READ +
        "for item in found.values():\n"
        "    item[2] = {program['code'] + ' ' + outcome['code']: [outcome['linked'], outcome['result']] for program in item[2] for outcome in program['outcomes'] if outcome['linked']}\n"
        "print('RESULTS' + json.dumps(found, sort_keys=True, default=as_number))\n"
    )
    answer = run(sys.executable, "-c", code, env=app_env)
    return json.loads(answer[answer.rindex("RESULTS") + len("RESULTS"):])


def find_postgres():
    version = int(query("SHOW server_version_num")[0][0]) // 10000
    if WINDOWS:
        folders = [Path(base) / "PostgreSQL" for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")) if base]
        found = [p for folder in folders for p in folder.glob("*/bin/pg_dump.exe")]
        found = {int(p.parent.parent.name.split(".")[0]): p.parent for p in found if p.parent.parent.name.split(".")[0].isdigit()}
        good = [number for number in found if number >= version]
        if good:
            return found[min(good)], ".exe"
    path = shutil.which("pg_dump")
    if path:
        return Path(path).parent, ".exe" if WINDOWS else ""
    raise Stop(f"pg_dump for PostgreSQL {version} was not found.")


def listeners(port):
    """The programs that listen on a port: {process ID: name}."""
    found = {}
    if WINDOWS:
        for line in run("netstat", "-ano", "-p", "TCP").splitlines():
            parts = line.split()
            # A listening port has 0.0.0.0:0 on the other side, in every language of Windows
            if len(parts) >= 5 and parts[1].endswith(f":{port}") and parts[2] == "0.0.0.0:0":
                name = run("tasklist", "/FI", f"PID eq {parts[-1]}", "/FO", "CSV", "/NH").split(",")[0].strip('"')
                found[parts[-1]] = name
    else:
        for line in run("ss", "-ltnpH", f"sport = :{port}").splitlines():
            for name, process in re.findall(r'"([^"]+)",pid=(\d+)', line):
                found[process] = name
    return found


def stop_app(port=None):
    port = port or PORT
    stopped = False
    for _ in range(20):
        found = listeners(port)
        if not found:
            return stopped
        for process, name in found.items():
            if not re.match(r"(python|flask|pt_main)", name, re.I):
                raise Stop(f"Port {port} is used by {name}, which is not the app. Close it and try again.")
            if WINDOWS:
                run("taskkill", "/F", "/T", "/PID", process, check=False)
            else:
                run("kill", "-9", process, check=False)
            stopped = True
        time.sleep(0.5)
    raise Stop("The app could not be stopped. Close the Flask window and try again.")


def free_port():
    """A port that nothing uses, and that no open browser tab knows."""
    with socket.socket() as found:
        found.bind(("127.0.0.1", 0))
        return found.getsockname()[1]


def start_app(port=None):
    """On the normal port, the app opens in its own window. On another port it is only for the checks."""
    port = port or PORT
    command = [sys.executable, "-m", "flask", "run", "--port", str(port)]
    if port != PORT:
        output = open(BACKUPS / "app_during_checks.log", "w", encoding="utf-8")
        hidden = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {"start_new_session": True}
        subprocess.Popen([*command, "--no-reload"], cwd=ROOT, env=app_env, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, **hidden)
    elif WINDOWS:
        subprocess.Popen(command, cwd=ROOT, env=app_env, creationflags=subprocess.CREATE_NEW_CONSOLE)
    else:
        subprocess.Popen(command, cwd=ROOT, env=app_env, stdout=open("/tmp/release_app.log", "w"), stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(60):
        time.sleep(1)
        try:
            if fetch("/api/auth/client_id", port)[0] == 200:
                return
        except OSError:
            pass
    raise Stop("The app did not start within a minute. " + ("See the Flask window for the reason." if port == PORT else f"The reason is in {BACKUPS / 'app_during_checks.log'}."))


def fetch(path, port=None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port or PORT}{path}", timeout=10) as answer:
            return answer.status, answer.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


def send(method, path, port=None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(f"http://127.0.0.1:{port or PORT}{path}", data=b"{}", method=method, headers={"Content-Type": "application/json"})
    try:
        with opener.open(request, timeout=10) as answer:
            return answer.status
    except urllib.error.HTTPError as error:
        return error.code


class Release:
    database_changed = code_changed = screens_changed = was_running = False
    installed = ()  # the packages that this release added
    backup = None  # the backup file, once it is tested
    copy = f"mcs_backup_test_{STAMP}"  # the restored backup. It stays until the end, to say what is different
    check_port = None  # where the app runs while it is checked

    def __init__(self, expected):
        self.expected = expected  # the commit that was tested

    def check(self):
        step("1. Check the project")
        if git("status", "--porcelain"):
            raise Stop("There is uncommitted work. Commit it first:\n" + git("status", "--short"))
        if git("rev-parse", BRANCH) != self.expected:
            raise Stop(f"The {BRANCH} branch is not the version that was tested.")
        if git("merge-base", "main", BRANCH) != git("rev-parse", "main"):
            raise Stop(f"{BRANCH} does not contain everything in main.")
        if git("rev-parse", "main") == self.expected:
            raise Stop("This release was already done. main has the new version. Nothing was changed.")
        if not (RELEASE / "dist" / "index.html").exists():
            raise Stop("The new screens are missing from release/dist.")
        if not (ROOT / ".venv").is_dir() or not os.path.samefile(sys.prefix, ROOT / ".venv"):
            raise Stop("Start this with START-RELEASE.cmd, so it uses the Python in .venv.")
        if shutil.disk_usage(Path.home()).free < 1_000_000_000:
            raise Stop("There is less than 1 GB free on this disk. Free some space for the backup first.")
        if DATABASE != "mcs" or CONNECT["host"] not in ("localhost", "127.0.0.1"):
            raise Stop(f"Expected the database mcs on this computer, but .env has {DATABASE} on {CONNECT['host']}.")
        self.branch = git("branch", "--show-current") or git("rev-parse", "HEAD")
        self.old_main = git("rev-parse", "main")
        try:
            self.bin, self.exe = find_postgres()
        except psycopg2.Error as error:
            raise Stop(f"Could not connect to PostgreSQL. Is it running? {error}")
        if any(query(is_done)[0][0] for is_done in MIGRATIONS.values()):
            raise Stop("The database already has the changes of this release. Nothing was changed.")
        undone = [name for name, is_done in EARLIER_MIGRATIONS.items() if not query(is_done)[0][0]]
        if undone:
            raise Stop(f"The database is older than expected. Missing: {', '.join(undone)}.")
        missing = run(sys.executable, "-c", "import flask, jwt, resend, google.oauth2.id_token, requests, psycopg2", check=False)
        if missing:
            raise Stop(f"Python packages are missing. Run: pip install -r requirements.txt\n{missing}")
        if PACKAGES and not list((RELEASE / "packages").glob("*.whl")):
            raise Stop("The new Python packages are missing from release/packages.")
        say("  OK: clean project, tested version, database mcs, PostgreSQL tools found")

    def tool(self, name, *args):
        return run(self.bin / f"{name}{self.exe}", *args, env=pg_env)

    def back_up(self):
        step("2. Stop the app and back up")
        self.was_running = stop_app()
        say("  The app was running and is stopped." if self.was_running else "  The app was not running.")
        say("  Open browser tabs can't reach the app until every check is done.")
        BACKUPS.mkdir(parents=True)
        file = BACKUPS / "mcs.dump"
        self.tool("pg_dump", "-d", DATABASE, "-Fc", "-f", file)

        # A backup only counts if it can be restored
        self.tool("createdb", self.copy)
        self.tool("pg_restore", "--exit-on-error", "--no-owner", "-d", self.copy, file)
        self.before = summary()
        self.must_be_the_same(self.copy, "The restored backup is not the same as the database.")
        self.backup = file
        say(f"  Backup: {file} ({file.stat().st_size // 1024} KB), restored and compared")
        say("  " + ", ".join(f"{name} {count}" for name, (count, _) in self.before.items()))
        self.explain_failed_release()

    def differences(self, database=None):
        """Every table that is not exactly as it was before the release."""
        return compare(self.before, summary(database), self.copy, database or DATABASE)

    def must_be_the_same(self, database, problem):
        found = self.differences(database)
        if found:
            raise Stop(problem + "\n" + "\n".join(f"    {line}" for line in found))

    def explain_failed_release(self):
        """A failed release keeps the database that it did not trust. This says what was different in the last one."""
        try:
            kept = [name for name, in query("SELECT datname FROM pg_database WHERE datname LIKE 'mcs\\_failed\\_%' ORDER BY 1 DESC", database="postgres")]
            file = kept and BACKUPS.parent / kept[0].removeprefix("mcs_failed_") / "mcs.dump"
            if not file or not file.exists():
                return
            copy = f"mcs_look_{STAMP}"
            self.tool("createdb", copy)
            try:
                self.tool("pg_restore", "--exit-on-error", "--no-owner", "-d", copy, file)
                found = compare(summary(copy), summary(kept[0]), copy, kept[0])
            finally:
                self.tool("dropdb", "--if-exists", copy)
            say(f"  For your information, this was different in the failed release that is kept as {kept[0]}:")
            for line in found or ["nothing"]:
                say(f"    {line}")
        except Exception as error:  # only information, so it never stops a release
            say(f"  The last failed release could not be compared: {error}")

    def migrate(self):
        step("3. Update the code" if not MIGRATIONS else "3. Update the database and the code")
        results = read_results()  # with the code and database from before
        self.install_packages()
        self.code_changed = True
        git("switch", BRANCH)
        if git("status", "--porcelain"):
            raise Stop("Some files could not be replaced. Close VS Code and other programs that use this folder, and try again.")
        for name, is_done in MIGRATIONS.items():
            self.database_changed = True
            started = time.time()
            self.tool("psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-d", DATABASE, "-f", ROOT / "database" / "migrations" / f"{name}.sql")
            if not query(is_done)[0][0]:
                raise Stop(f"{name} finished, but its change is not in the database.")
            say(f"  {name}: done in {time.time() - started:.1f} seconds")
        self.must_be_the_same(None, "Saved data changed during the update:")
        say("  Everything that was saved is exactly the same.")
        after = read_results()
        allowed, unexpected = compare_results(results, after)
        if unexpected:
            raise Stop("A grade or an outcome result would change that must stay the same:\n" + "\n".join(f"    {line}" for line in unexpected))
        say(f"  Every percentage, final grade, result per student and program outcome is exactly the same: {sum(len(item[0]) for item in after.values())} students in {len(after)} classes.")
        say(f"  Expected changes in \"Reached the target\", because students without a result are left out now: {len(allowed) or 'none'}")
        for line in allowed:
            say(f"    {line}")
        self.check_exports()
        self.compare_structure()

    def install_packages(self):
        """From the files in release/, so this works without the internet."""
        new = [package for name, package in PACKAGES.items() if run(sys.executable, "-c", f"import {name}", check=False)]
        if new:
            self.installed = tuple(new)
            run(sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-index", "--no-deps", "--find-links", RELEASE / "packages", *new)
            say(f"  Installed: {', '.join(new)}")

    def check_exports(self):
        """Make the Excel file of every real class once. Nothing is saved."""
        code = (
            "from src.database import db_cursor\n"
            "from src.grades.class_export import export_class\n"
            "from src.grades.class_grades import all_classes\n"
            "from src.utils.errors import ApiError\n"
            "with db_cursor() as cursor:\n"
            "    classes = all_classes(cursor)\n"
            "made = 0\n"
            "for item in classes:\n"
            "    try:\n"
            "        name, content = export_class(item['id'])\n"
            "        assert name.endswith('.xlsx') and content[:2] == b'PK'\n"
            "        made += 1\n"
            "    except ApiError:\n"
            "        pass\n"
            "print(f'EXPORTS{made} of {len(classes)}')\n"
        )
        answer = run(sys.executable, "-c", code, env=app_env)
        say(f"  The Excel export works for {answer[answer.rindex('EXPORTS') + len('EXPORTS'):].strip()} classes. The others have no students or assessments yet.")

    def compare_structure(self):
        """Compare the tables with a new database from schema.sql."""
        empty = f"mcs_empty_test_{STAMP}"
        self.tool("createdb", empty)
        try:
            self.tool("psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-d", empty, "-f", ROOT / "database" / "schema.sql")
            here, new = structure(), structure(empty)
        finally:
            self.tool("dropdb", "--if-exists", empty)
        extra = {item for item in here - new if not item[1].startswith("rollback_")}
        if extra or new - here:
            say("  NOTE: the tables are not exactly like database/schema.sql. This is harmless, but please tell me:")
            for item in sorted(map(str, extra | (new - here)))[:20]:
                say(f"    {item}")
        else:
            say("  The tables are exactly like a new database from database/schema.sql.")

    def merge(self):
        step("4. Merge into main and install the new screens")
        git("switch", "main")
        git("merge", "--ff-only", BRANCH)
        if git("rev-parse", "main") != self.expected or git("status", "--porcelain"):
            raise Stop("main is not the tested version after the merge.")
        self.screens_changed = True
        if DIST.exists():
            shutil.copytree(DIST, BACKUPS / "dist")
            shutil.rmtree(DIST)
        shutil.copytree(RELEASE / "dist", DIST)
        say(f"  main is now {git('log', '--oneline', '-1')}")

    def check_app(self):
        """The app runs on a port that no browser tab knows, so nobody can change anything during the checks."""
        step("5. Check the new app")
        self.check_port = port = free_port()
        start_app(port)
        page = fetch("/", port)[1]
        script = re.search(r'src="(/assets/[^"]+\.js)"', page)
        locked = lambda *paths: all(fetch(path, port)[0] == 401 for path in paths)
        checks = {
            "the new screens open": script and (RELEASE / "dist" / script[1].lstrip("/")).exists() and fetch(script[1], port)[0] == 200,
            "Google sign-in has a client ID": "apps.googleusercontent.com" in fetch("/api/auth/client_id", port)[1],
            "classes and grades need a login": locked("/api/classes", "/api/classes/1/grades", "/api/classes/1/export", "/api/classes/1/assessments", "/api/courses"),
            "the Admin area needs a login": locked("/api/admin/users", "/api/admin/programs", "/api/admin/grading_scale", "/api/admin/school_years", "/api/admin/courses", "/api/admin/catalog/review"),
            "categories need a login": send("PUT", "/api/classes/1/categories", port) == 401 and send("POST", "/api/classes/1/categories/merge", port) == 401,
            "the normal address is closed during the checks": not listeners(PORT),
            "there is an active admin": query("SELECT count(*) FROM users WHERE role = 'admin' AND status = 'active'")[0][0] > 0,
        }
        stop_app(port)
        self.check_port = None
        # The last check, with nothing running that could change anything
        different = self.differences()
        checks["the data is still the same"] = not different
        for name, passed in checks.items():
            say(f"  {'OK' if passed else 'FAILED'}: {name}")
        for line in different:
            say(f"    {line}")
        if not all(checks.values()):
            raise Stop("A check failed. " + "; ".join(different))

    def open_app(self):
        step("6. Open the app")
        start_app()
        say("  OK: the app is open again")

    def roll_back(self):
        step("Putting everything back")
        for port in (self.check_port, PORT):
            if port and self.backup and stop_app(port):
                say("  The new app is stopped.")
        if self.backup and (self.database_changed or self.differences()):
            failed = f"mcs_failed_{STAMP}"
            query("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()", (DATABASE,), "postgres")
            query(f'ALTER DATABASE "{DATABASE}" RENAME TO "{failed}"', database="postgres")
            self.tool("createdb", DATABASE)
            self.tool("pg_restore", "--exit-on-error", "--no-owner", "-d", DATABASE, self.backup)
            self.must_be_the_same(None, "The restored database is not the same as before:")
            say(f"  The database is restored from the backup. The other one is kept as {failed}.")
        if self.code_changed:
            # There was no uncommitted work at the start, so nothing of the person can be lost. A file that is
            # open in another program can't be replaced, but it still has its old content, so it stays as it is.
            git("update-ref", "refs/heads/main", self.old_main)
            git("symbolic-ref", "HEAD", "refs/heads/main")
            git("reset", "--quiet")
            git("checkout", "--", ".")
            for name in git("ls-files", "--others", "--exclude-standard").splitlines():
                (ROOT / name).unlink(missing_ok=True)
            if git("status", "--porcelain"):
                raise Stop("Some files are not back. Close other programs, then run: git reset --hard main")
            git("switch", self.branch) if self.branch != "main" else None
            say("  The code is back to the previous version.")
        if self.installed:
            run(sys.executable, "-m", "pip", "uninstall", "--quiet", "--disable-pip-version-check", "-y", *(package.split("==")[0] for package in self.installed), check=False)
            say(f"  Removed again: {', '.join(self.installed)}")
        if self.screens_changed and (BACKUPS / "dist").exists():
            shutil.rmtree(DIST, ignore_errors=True)
            shutil.copytree(BACKUPS / "dist", DIST)
            say("  The previous screens are back.")
        if self.was_running:
            start_app()
            say("  The previous app is running again.")

    def clean_up(self):
        if hasattr(self, "bin"):
            self.tool("dropdb", "--if-exists", self.copy)

    def go(self):
        try:
            for part in (self.check, self.back_up, self.migrate, self.merge, self.check_app, self.open_app):
                part()
        except BaseException as error:
            say(f"\nTHE RELEASE FAILED: {error if isinstance(error, Stop) else type(error).__name__ + ': ' + str(error)}")
            if not isinstance(error, (Stop, KeyboardInterrupt)):
                say(traceback.format_exc())
            try:
                self.roll_back()
                say("\nRESULT: FAILED, AND EVERYTHING IS BACK TO THE PREVIOUS VERSION")
            except BaseException as problem:
                say(f"\nRESULT: FAILED, AND THIS COULD NOT BE PUT BACK: {problem}")
                say(f"Don't use the app. The backup is safe here: {self.backup}")
            self.clean_up()
            return 1
        self.clean_up()
        say("\nRESULT: RELEASED")
        say(f"Open http://127.0.0.1:{PORT} and press Ctrl+F5. Keep the new Flask window open.")
        say(f"The backup is in {BACKUPS}. Nothing was pushed to GitHub.")
        return 0


def main():
    os.chdir(ROOT)
    # Every run has its own file, so a second try never hides why the first one failed. result.txt is the last one
    for name in ("result.txt", f"result_{STAMP}.txt"):
        log_files.append(open(RELEASE / name, "w", encoding="utf-8"))
    code = Release((RELEASE / "commit.txt").read_text().strip()).go()
    for file in log_files:
        file.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
