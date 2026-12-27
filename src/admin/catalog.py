"""
Importing the catalog of the school from CSV files, for admins.

The files are in the folder catalog, and docs in the README. The preview compares every row with what is
saved: colleges, programs and courses by code, and departments by name. New records are added. A
difference with a saved record is only used if an admin chose it, and nothing is ever deleted. Every
imported record keeps the link to its official page and needs a review, see catalog_review.py.

A program is known by its name in the files, because some have no official code on an open page. Such
a program is left out until the admin types a code. A curriculum without a year works the same way.
"""
import hashlib
import json
import re

from ..classes.courses import CODE_LENGTH, NAME_LENGTH
from ..database import db_cursor
from ..grades.class_grades import fetch_dicts
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from .accounts import lock_admins
from .courses import TYPES

FILES = ("colleges", "departments", "programs", "courses", "program_courses", "outcomes")
ROW_LIMIT = 5000  # per file
NAMES = {
    "colleges": ("college", "colleges"), "departments": ("department", "departments"), "programs": ("program", "programs"),
    "courses": ("course", "courses"), "program_courses": ("program link", "program links"), "outcomes": ("outcome", "outcomes"),
}


def _same_department(name: str) -> str:
    """Department of Physics, Physics Department and Physics are the same one."""
    return " ".join(word for word in re.findall(r"\w+", name.lower().replace("&", " and ")) if word not in ("department", "of", "the"))


def _same_code(code: str) -> str:
    return re.sub(r"[\s-]", "", code).upper()


class _Rows:
    """Reads the rows of the files. A problem is kept with its file and line, so all are shown at once."""

    def __init__(self, files):
        if not isinstance(files, dict) or not files or set(files) - set(FILES):
            raise ApiError("Choose the CSV files of the catalog.")
        for rows in files.values():
            if not isinstance(rows, list) or len(rows) > ROW_LIMIT or not all(isinstance(row, dict) and isinstance(row.get("values"), dict) for row in rows):
                raise ApiError(f"The files are not in the right format, or one has more than {ROW_LIMIT} rows.")
        self.files, self.errors = files, []

    def of(self, file):
        """Every row that has no problem of its own, as {column: text or None}."""
        for row in self.files.get(file, []):
            values = {name: value.strip() or None for name, value in row["values"].items() if isinstance(value, str)}
            self.place = {"file": file, "line": row.get("line")}
            if re.match(r"https?://\S+$", values.get("source") or "") is None or len(values["source"]) > 500:
                self.wrong("It needs a source: the link to the official page.")
                continue
            yield values

    def wrong(self, message):
        self.errors.append({**self.place, "message": message})

    def text(self, values, column, length, required=True) -> str | None:
        value = values.get(column)
        if value is None and required:
            self.wrong(f"{column} is empty.")
        elif value is not None and len(value) > length:
            self.wrong(f"{column} can't be longer than {length} characters.")
        else:
            return value
        return None

    def year(self, value) -> int | None:
        if value is None:
            return None
        if re.fullmatch(r"[0-9]{4}", value) and 1950 <= int(value) <= 2100:
            return int(value)
        self.wrong("curriculum_year must be a year from 1950 to 2100.")
        return None


def _compare(saved: dict | None, wanted: dict) -> tuple[str, dict]:
    """The status of a record, and its differences as {field: [saved, wanted]}. An empty value in the file changes nothing."""
    if saved is None:
        return "new", {}
    changes = {field: [saved[field], value] for field, value in wanted.items() if value is not None and saved[field] != value}
    return ("changed" if changes else "same"), changes


def _make_plan(cursor, data) -> dict:
    """
    What an import would do. Each item has a status: "new" is added, "changed" is only used if its key was
    chosen, "same" changes nothing, and "left_out" can't be imported, with the reason. `needs` has the keys
    that must be chosen first. Items also have what _save needs: row, and records of other items as ref.
    """
    if not isinstance(data, dict):
        raise ApiError("Choose the CSV files of the catalog.")
    typed = data.get("programs") or {}
    if not isinstance(typed, dict) or not all(isinstance(value, dict) and all(isinstance(text, str) for text in value.values()) for value in typed.values()):
        raise ApiError("The codes and years are not in the right format.")
    files, items = _Rows(data.get("files")), []

    def add(kind, key, name, status, source, note=None, **more):
        items.append({"key": f"{kind}:{key}", "kind": kind, "name": name, "status": status, "source": source, "note": note, "changes": {}, "needs": [], **more})
        return items[-1]

    def is_repeated(found, key, what):
        if key in found:
            files.wrong(f"{what} is in this file twice.")
        return key in found

    # ---- Colleges and departments
    saved = fetch_dicts(cursor, "SELECT id, code, name AS college_name FROM colleges ORDER BY id")
    college_of = {row["code"]: {"id": row["id"], "code": row["code"]} for row in saved}
    seen = set()
    for row in files.of("colleges"):
        code, name = files.text(row, "code", CODE_LENGTH), files.text(row, "name", NAME_LENGTH)
        if code is None or name is None or is_repeated(seen, code.upper(), code):
            continue
        code = code.upper()
        seen.add(code)
        found = next((other for other in saved if other["code"] == code), None) or next((other for other in saved if other["college_name"].lower() == name.lower()), None)
        status, changes = _compare(found and {"college": found["code"], **found}, {"college": code, "college_name": name})
        ref = college_of[found["code"]] if found else {"id": None}
        ref["code"] = code
        college_of[code] = ref
        add("colleges", code, f"{code}, {name}", status, row["source"], row.get("note"), changes=changes, ref=ref, row={"code": code, "name": name})

    def find_college(row):
        code = row.get("college")
        if code is None:
            return None
        if code.upper() not in college_of:
            files.wrong(f"The college {code} is not in the files, and not saved.")
        return college_of.get(code.upper())

    saved = fetch_dicts(cursor, "SELECT d.id, d.name AS department_name, c.code AS college FROM departments d LEFT JOIN colleges c ON c.id = d.college_id ORDER BY d.id")
    department_of = {}
    for row in saved:
        department_of.setdefault(_same_department(row["department_name"]), {"id": row["id"], "name": row["department_name"]})
    seen = set()
    for row in files.of("departments"):
        name, college = files.text(row, "name", NAME_LENGTH), find_college(row)
        if name is None or is_repeated(seen, _same_department(name), name):
            continue
        same = _same_department(name)
        seen.add(same)
        found = next((other for other in saved if other["department_name"].lower() == name.lower()), None) or next(
            (other for other in saved if _same_department(other["department_name"]) == same), None)
        status, changes = _compare(found, {"department_name": name, "college": college and college["code"]})
        ref = {"id": found["id"] if found else None, "name": found["department_name"] if found else name}
        department_of[same] = ref
        add("departments", same, name, status, row["source"], row.get("note"), changes=changes, ref=ref, row={"name": name, "college": college})

    def find_department(row):
        name = row.get("department")
        if name is None:
            return None
        if _same_department(name) not in department_of:
            files.wrong(f"The department {name} is not in the files, and not saved.")
        return department_of.get(_same_department(name))

    # ---- Programs. A code or year that the files do not have is typed by the admin
    saved = {
        row["code"]: row for row in fetch_dicts(
            cursor,
            "SELECT p.id, p.code, p.name AS program_name, c.code AS college, d.name AS department_name, "
            "ARRAY(SELECT code::text FROM outcomes o WHERE o.program_id = p.id ORDER BY display_order, id) AS outcomes "
            "FROM programs p LEFT JOIN colleges c ON c.id = p.college_id LEFT JOIN departments d ON d.id = p.department_id ORDER BY p.code"
        )
    }
    program_of, open_programs, codes = {}, [], set()
    without_year = {
        row["values"].get("program_name", "").strip().lower() for row in files.files.get("program_courses", [])
        if isinstance(row["values"].get("program_name"), str) and not str(row["values"].get("curriculum_year") or "").strip()
    }
    for row in files.of("programs"):
        name, college, department = files.text(row, "name", NAME_LENGTH), find_college(row), find_department(row)
        if name is None or is_repeated(program_of, name.lower(), name):
            continue
        own = {field: (text.strip() or None) for field, text in typed.get(name, {}).items()}
        code, year = row.get("code") or own.get("code"), files.year(row.get("curriculum_year") or own.get("year"))
        code = code and code.upper()
        needs_code, needs_year = row.get("code") is None, name.lower() in without_year and row.get("curriculum_year") is None
        if needs_code or needs_year:
            open_programs.append({
                "name": name, "college": college and college["code"], "code": code, "source": row["source"], "note": row.get("note"),
                "needs_code": needs_code, "needs_year": needs_year, "year": year,
            })
        if code is not None and len(code) > CODE_LENGTH:
            files.wrong(f"The code {code} can't be longer than {CODE_LENGTH} characters.")
            code = None
        if code is not None and code in codes:
            files.wrong(f"Two programs have the code {code}.")
            code = None
        program_of[name.lower()] = ref = {"id": None, "code": code, "name": name, "year": year, "saved": saved.get(code)}
        if code is None:
            add("programs", name.lower(), name, "left_out", row["source"], row.get("note"), reason="It has no code yet.")
            continue
        codes.add(code)
        found = saved.get(code)
        status, changes = _compare(found, {"program_name": name, "college": college and college["code"], "department_name": department and department["name"]})
        ref["id"] = found and found["id"]
        ref["key"] = add(
            "programs", code, f"{code}, {name}", status, row["source"], row.get("note"), changes=changes, ref=ref,
            row={"code": code, "name": name, "college": college, "department": department}
        )["key"]

    def find_program(row):
        name = files.text(row, "program_name", NAME_LENGTH)
        if name is None:
            return None
        if name.lower() not in program_of:
            files.wrong(f"The program {name} is not in programs.csv.")
        return program_of.get(name.lower())

    # ---- Courses
    saved = fetch_dicts(
        cursor,
        "SELECT c.id, c.code, c.name AS course_name, c.is_ge, d.name AS department_name, "
        "(SELECT count(*) FROM classes cl WHERE cl.course_id = c.id AND cl.deleted_at IS NULL) AS class_count "
        "FROM courses c LEFT JOIN departments d ON d.id = c.department_id ORDER BY c.id DESC"
    )
    saved_courses = {**{_same_code(row["code"]): row for row in saved}, **{row["code"].upper(): row for row in saved}}
    course_of = {}
    for row in files.of("courses"):
        code, name, department = files.text(row, "code", CODE_LENGTH), files.text(row, "name", NAME_LENGTH, required=False), find_department(row)
        if code is None or is_repeated(course_of, _same_code(code), code):
            continue
        if row.get("is_ge") not in ("yes", "no", None):
            files.wrong("is_ge must be yes or no.")
            continue
        is_ge = row.get("is_ge") == "yes"
        found = saved_courses.get(code.upper()) or saved_courses.get(_same_code(code))
        # "no" only means that the page does not say it, so it never removes GE from a saved course
        status, changes = _compare(found, {"course_name": name, "is_ge": is_ge or None, "department_name": department and department["name"]})
        ref = {"id": found and found["id"], "code": found["code"] if found else code, "is_ge": found["is_ge"] if found else is_ge}
        course_of[_same_code(code)] = ref
        ref["key"] = add(
            "courses", ref["code"].upper(), f"{ref['code']}, {name or 'no official name yet'}", status, row["source"], row.get("note"), changes=changes, ref=ref,
            class_count=found["class_count"] if found else 0, row={"code": code, "name": name, "is_ge": is_ge, "department": department}
        )["key"]
    for same, row in saved_courses.items():
        course_of.setdefault(same, {"id": row["id"], "code": row["code"], "is_ge": row["is_ge"], "key": None})

    # ---- The courses of programs
    saved = {
        (row["program_id"], row["course_id"], row["curriculum_year"]): row
        for row in fetch_dicts(cursor, "SELECT id, program_id, course_id, curriculum_year, type FROM program_courses")
    }
    seen = set()
    for row in files.of("program_courses"):
        program, code, kind = find_program(row), files.text(row, "course", CODE_LENGTH), row.get("type")
        year = files.year(row.get("curriculum_year"))
        if program is None or code is None:
            continue
        if kind not in TYPES:
            files.wrong("type must be major, service, elective or ge.")
            continue
        course = course_of.get(_same_code(code))
        if course is None:
            files.wrong(f"The course {code} is not in the files, and not saved.")
            continue
        if is_repeated(seen, (program["name"], course["code"], year), f"{code} in {program['name']}"):
            continue
        seen.add((program["name"], course["code"], year))
        year = year or program["year"]
        name = f"{course['code']} in {program['code'] or program['name']}{f', {year}' if year else ''}"
        key, more = f"{program['name'].lower()}/{course['code'].upper()}/{year}", {"group": program["code"] or program["name"]}
        reason = "Its program has no code yet." if program["code"] is None else "The year of the curriculum is missing." if year is None else None
        if reason:
            add("program_courses", key, name, "left_out", row["source"], reason=reason, **more)
            continue
        found = saved.get((program["id"], course["id"], year))
        status, changes = _compare(found and {"course_type": TYPES[found["type"]]}, {"course_type": TYPES[kind]})
        # A course has to be GE before it can be linked as GE
        needs = [course["key"]] if kind == "ge" and not course["is_ge"] and course["key"] else []
        if kind == "ge" and not course["is_ge"] and not needs:
            add("program_courses", key, name, "left_out", row["source"], reason="This course is not general education.", **more)
            continue
        add("program_courses", key, f"{name}, {TYPES[kind]}", status, row["source"], changes=changes, needs=needs if status != "same" else [],
            row={"id": found and found["id"], "program": program, "course": course, "type": kind, "year": year}, **more)

    # ---- Outcomes
    saved = {(row["program_id"], row["code"].upper()): row for row in fetch_dicts(cursor, "SELECT id, program_id, code, description FROM outcomes")}
    cursor.execute("SELECT program_id, code FROM deleted_outcome_codes")
    deleted, seen, extra = set(cursor.fetchall()), set(), {}
    for row in files.of("outcomes"):
        program, code, description = find_program(row), files.text(row, "code", 10), files.text(row, "description", 500)
        if program is None or code is None or description is None or is_repeated(seen, (program["name"], code.upper()), f"{code} of {program['name']}"):
            continue
        seen.add((program["name"], code.upper()))
        name, key = f"{program['code'] or program['name']} {code}: {description}", f"{program['name'].lower()}/{code.upper()}"
        if program["code"] is None or (program["id"], code.upper()) in deleted:
            add("outcomes", key, name, "left_out", row["source"], reason="Its program has no code yet." if program["code"] is None else "This code belonged to a deleted outcome.")
            continue
        found = saved.get((program["id"], code.upper())) if program["id"] else None
        status, changes = _compare(found, {"description": description})
        item = add("outcomes", key, name if status != "changed" else f"{program['code']} {found['code']}", status, row["source"], changes=changes,
                   row={"id": found and found["id"], "program": program, "code": code, "description": description})
        if status == "new" and program["saved"]:
            if program["saved"]["program_name"] is None:
                item["needs"].append(program["key"])
            if program["saved"]["outcomes"]:
                item["needs"].append(f"add_outcomes:{program['code']}")
                extra.setdefault(program["code"], (program, [], row["source"]))[1].append(code)
    for code, (program, new, source) in extra.items():
        items.append({
            "key": f"add_outcomes:{code}", "kind": "add_outcomes", "name": f"{code}: add {len(new)} more outcomes", "status": "changed", "source": source, "note": None,
            "changes": {"outcomes": [", ".join(program["saved"]["outcomes"]), ", ".join(program["saved"]["outcomes"] + new)]}, "needs": [],
        })

    unknown = [name for name in typed if name.lower() not in program_of]
    if unknown:
        raise ApiError("One of the programs is not in the files. Choose the files again.")
    unnamed = [row for row in fetch_dicts(cursor, "SELECT code FROM programs WHERE name IS NULL ORDER BY code") if row["code"] not in codes]
    return {"items": items, "errors": files.errors, "open_programs": open_programs, "unnamed_programs": [row["code"] for row in unnamed]}


def _show(plan: dict) -> dict:
    """The plan for the browser, without the records of the database."""
    hidden = ("ref", "row")
    shown = {**plan, "items": [{field: value for field, value in item.items() if field not in hidden} for item in plan["items"]]}
    return {**shown, "token": hashlib.sha256(json.dumps(shown, sort_keys=True).encode()).hexdigest()}


def preview_catalog(data) -> dict:
    with db_cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return _show(_make_plan(cursor, data))


# ---- Saving

def _id(ref: dict | None) -> int | None:
    return ref and ref["id"]


def _add(cursor, item: dict):
    row, source, kind = item["row"], item["source"], item["kind"]
    if kind == "colleges":
        cursor.execute("INSERT INTO colleges (code, name, needs_review, source) VALUES (%s, %s, true, %s) RETURNING id", (row["code"], row["name"], source))
    elif kind == "departments":
        cursor.execute("INSERT INTO departments (name, college_id, needs_review, source) VALUES (%s, %s, true, %s) RETURNING id", (row["name"], _id(row["college"]), source))
    elif kind == "programs":
        cursor.execute(
            "INSERT INTO programs (code, name, college_id, department_id, needs_review, source) VALUES (%s, %s, %s, %s, true, %s) RETURNING id",
            (row["code"], row["name"], _id(row["college"]), _id(row["department"]), source)
        )
    elif kind == "courses":
        cursor.execute(
            "INSERT INTO courses (code, name, is_ge, department_id, needs_review, source) VALUES (%s, %s, %s, %s, true, %s) RETURNING id",
            (row["code"], row["name"], row["is_ge"], _id(row["department"]), source)
        )
    elif kind == "program_courses":
        cursor.execute(
            "INSERT INTO program_courses (program_id, course_id, type, curriculum_year, needs_review, source) VALUES (%s, %s, %s, %s, true, %s) RETURNING id",
            (_id(row["program"]), _id(row["course"]), row["type"], row["year"], source)
        )
    else:
        cursor.execute(
            "INSERT INTO outcomes (program_id, code, description, display_order, needs_review, source) "
            "SELECT %s, %s, %s, COALESCE(max(display_order), 0) + 1, true, %s FROM outcomes WHERE program_id = %s RETURNING id",
            (_id(row["program"]), row["code"], row["description"], source, _id(row["program"]))
        )
    item.setdefault("ref", {})["id"] = cursor.fetchone()[0]


def _change(cursor, item: dict):
    """Use the differences of one saved record."""
    row, kind, changes = item["row"], item["kind"], item["changes"]
    record_id = item["ref"]["id"] if "ref" in item else row["id"]
    values = {
        "college": ("code", row.get("code")) if kind == "colleges" else ("college_id", _id(row.get("college"))),
        "college_name": ("name", row.get("name")), "program_name": ("name", row.get("name")), "course_name": ("name", row.get("name")),
        "department_name": ("name", row.get("name")) if kind == "departments" else ("department_id", _id(row.get("department"))),
        "is_ge": ("is_ge", row.get("is_ge")), "course_type": ("type", row.get("type")), "description": ("description", row.get("description")),
    }
    used = [values[field] for field in changes]
    # Only names from the table above can be a column
    columns = "".join(f"{column} = %s, " for column, _ in used)
    cursor.execute(f"UPDATE {kind} SET {columns}needs_review = true, source = %s WHERE id = %s", (*(value for _, value in used), item["source"], record_id))
    if kind == "courses":
        # A class whose own name is now the same uses the one of the course again
        cursor.execute("UPDATE classes SET custom_name = NULL WHERE course_id = %s AND custom_name = %s", (record_id, row["name"]))
    add_to_log(cursor, "update_from_catalog", item["name"], changes)


def count_items(kinds: dict) -> str:
    """"1 program, 13 outcomes" """
    return ", ".join(f"{number} {NAMES[kind][number != 1]}" for kind, number in kinds.items() if number)


def import_catalog(data) -> dict:
    """Save what the preview showed, with the differences that the admin chose. All of it, or nothing."""
    with db_cursor() as cursor:
        lock_admins(cursor)
        # Nobody adds or changes one of these between the check and saving it. Reading stays possible
        cursor.execute("LOCK TABLE colleges, departments, programs, courses, program_courses, outcomes, deleted_outcome_codes IN SHARE ROW EXCLUSIVE MODE")
        plan = _make_plan(cursor, data)
        if _show(plan)["token"] != data.get("token"):
            raise ApiError("Something changed after the preview. Check the new preview.", 409)
        if plan["errors"]:
            raise ApiError("Fix the files first.")
        accepted, choices = data.get("accepted") or [], {item["key"] for item in plan["items"] if item["status"] == "changed"}
        if not isinstance(accepted, list) or not all(isinstance(key, str) for key in accepted) or set(accepted) - choices:
            raise ApiError("Choose again which differences to use.")
        added, changed, skipped = dict.fromkeys(FILES, 0), dict.fromkeys(FILES, 0), 0
        for item in plan["items"]:  # colleges first and outcomes last, so what they belong to is saved already
            if item["kind"] == "add_outcomes":
                continue
            is_wanted = item["status"] == "new" or item["key"] in accepted
            if is_wanted and all(key in accepted for key in item["needs"]):
                (_add if item["status"] == "new" else _change)(cursor, item)
                (added if item["status"] == "new" else changed)[item["kind"]] += 1
            elif item["status"] in ("new", "changed"):
                skipped += 1
        if not any(added.values()) and not any(changed.values()):
            raise ApiError("There is nothing to import.", 409)
        add_to_log(cursor, "import_catalog", "MSU-IIT catalog", {
            field: [None, text] for field, text in (("catalog_added", count_items(added)), ("catalog_changed", count_items(changed))) if text
        })
        return {"added": sum(added.values()), "changed": sum(changed.values()), "skipped": skipped}
