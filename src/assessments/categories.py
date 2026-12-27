"""
The weighted categories of a class. Every assessment is in one, and has no weight of its own. Every
change here needs the class for itself (lock_class), so two people can't pass 100% together.

The weights can't go over 100%. A class from before categories can be over it already. It keeps working,
and a change may lower its total but never raise it.

Attendance can be one of the categories. It is turned on and off in attendance/settings.py, and has no assessments.

An assessment that is not counted, such as practice work, affects no grade and no outcome.
"""
import hashlib
import json

from ..grades.class_grades import describe_grade, fetch_dicts, get_class_label, read_categories, read_counted, read_grades
from ..grades.grade_rules import BY_POINTS, EQUALLY, find_shares
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from ..utils.validation import read_text, read_weight

SUGGESTED = (("Quizzes", "0.25"), ("Projects", "0.25"), ("Midterm exam", "0.20"), ("Final exam", "0.30"))
COUNTING_NAMES = {BY_POINTS: "by points", EQUALLY: "equally"}
NAME_LENGTH = 100  # as long as the title of an assessment
LIMIT = 100


def show_percent(weight) -> str:
    """0.125 as 12.5%"""
    text = f"{float(weight) * 100:.2f}".rstrip("0").rstrip(".")
    return f"{text}%"


def describe(categories) -> str:
    """In one line, for the change log."""
    return ", ".join(
        f"{item['name']} {show_percent(item['weight'])} {'from attendance' if item['is_attendance'] else COUNTING_NAMES[item['counting']]}" for item in categories
    )


def read_shares(cursor, class_id: int) -> dict[str, float]:
    """How much of the final grade each assessment that counts is, by title."""
    return {title: float(share) for title, share in find_shares(*read_counted(cursor, class_id)).items()}


def _insert(cursor, class_id: int, order: int, name: str, weight, counting: str):
    cursor.execute(
        "INSERT INTO grade_categories (class_id, name, weight, counting, display_order) VALUES (%s, %s, %s, %s, %s)", (class_id, name, weight, counting, order)
    )


def add_suggested(cursor, class_id: int):
    """What a new class starts with. The teacher can change all of it."""
    for order, (name, weight) in enumerate(SUGGESTED, start=1):
        _insert(cursor, class_id, order, name, weight, BY_POINTS)


# ---- What a change does to the grades

def confirm_grades(cursor, class_id: int, before: dict, token, always: bool = False):
    """
    Call this after a change, with the grades from before it. If the change gives anybody another grade, the
    teacher has to see the old and new ones first: this stops with the list and a token, which also undoes the
    change. The same request with that token is saved, unless anything is different by then.
    """
    after = read_all_grades(cursor, class_id)
    students = fetch_dicts(
        cursor, "SELECT st.id, student_number, first_name, last_name FROM students st JOIN enrollments e ON e.student_id = st.id "
        "WHERE e.class_id = %s ORDER BY last_name, first_name, student_number", (class_id,)
    )
    changes = [
        {"student_number": row["student_number"], "first_name": row["first_name"], "last_name": row["last_name"], "old": before[row["id"]], "new": after[row["id"]]}
        for row in students if before[row["id"]] != after[row["id"]]
    ]
    places = fetch_dicts(cursor, "SELECT id, category_id, is_counted FROM assessments WHERE class_id = %s ORDER BY id", (class_id,))
    late = fetch_dicts(cursor, "SELECT late_percent FROM classes WHERE id = %s", (class_id,))[0]["late_percent"]
    seen = [str(late), sorted(before.items()), sorted(after.items()), describe(read_categories(cursor, class_id)), [list(place.values()) for place in places]]
    right_token = hashlib.sha256(json.dumps(seen).encode()).hexdigest()
    if token == right_token or (token is None and not always and not changes):
        return
    raise ApiError(
        "Check the old and new grades first." if token is None else "A grade or category changed in the meantime. Look at the changes again.", 409,
        code="confirm_grades", data={"changes": changes, "graded_count": sum(grade["percentage"] is not None for grade in before.values()), "token": right_token}
    )


def read_all_grades(cursor, class_id: int) -> dict[int, dict]:
    """The grade of every student as text, by the ID of the student."""
    return {student: describe_grade(result.grade) for student, result in read_grades(cursor, class_id).items()}


# ---- Changing them

def _read_form(values, saved: dict[int, dict]) -> list[dict]:
    if not isinstance(values, list) or not all(isinstance(value, dict) for value in values):
        raise ApiError("The categories are not in the right format.")
    if not 1 <= len(values) <= LIMIT:
        raise ApiError(f"A class needs 1 to {LIMIT} categories.")
    categories = []
    for value in values:
        old = saved.get(value.get("id")) if type(value.get("id")) is int else None
        if value.get("id") is not None and old is None:
            raise ApiError("The categories were changed somewhere else. Refresh the page and try again.", 409, code="categories_changed")
        name = read_text(value.get("name"), "Category name", NAME_LENGTH)
        if any(name.lower() == other["name"].lower() for other in categories):
            raise ApiError(f"There are two categories named {name}.")
        if old and old["is_attendance"]:
            value = {**value, "counting": old["counting"]}  # there is nothing to choose
        if value.get("counting") not in COUNTING_NAMES:
            raise ApiError(f"Choose how the assessments in {name} count.")
        categories.append({"id": old and old["id"], "name": name, "weight": read_weight(value.get("weight"), name, old and old["weight"]), "counting": value["counting"], "is_attendance": bool(old and old["is_attendance"])})
    if len({item["id"] for item in categories if item["id"]}) != sum(item["id"] is not None for item in categories):
        raise ApiError("One category is in the list twice.")
    if all(item["is_attendance"] for item in categories):
        raise ApiError("A class needs at least one category for assessments.")
    total, old_total = (sum(item["weight"] for item in items) for items in (categories, saved.values()))
    if total > max(1, old_total):
        limit = f"They can't go over {show_percent(old_total)}, and should be 100%." if old_total > 1 else "They can't go over 100%."
        raise ApiError(f"The categories add up to {show_percent(total)}. {limit}", code="over_100")
    return categories


def save_categories(cursor, class_id: int, data: dict):
    """
    Add, change, reorder and remove categories in one step. saved_ids are the ones that the form started with,
    so a category that somebody added in the meantime is never removed.
    """
    saved = {category["id"]: category for category in read_categories(cursor, class_id)}
    if not isinstance(data.get("saved_ids"), list) or data["saved_ids"] != [key for key in saved]:
        raise ApiError("The categories were changed somewhere else. Refresh the page and try again.", 409, code="categories_changed")
    wanted, before = _read_form(data.get("categories"), saved), read_all_grades(cursor, class_id)
    for key in set(saved) - {category["id"] for category in wanted}:
        if saved[key]["is_attendance"]:
            raise ApiError("Attendance counts in the grade. Turn it off in the Attendance settings to remove this category.", 409, code="category_used")
        [found] = fetch_dicts(cursor, "SELECT count(*) AS number FROM assessments WHERE category_id = %s", (key,))
        if found["number"]:
            them = "1 assessment" if found["number"] == 1 else f"{found['number']} assessments"
            raise ApiError(f"{saved[key]['name']} has {them}. Move {'it' if found['number'] == 1 else 'them'} to another category first.", 409, code="category_used")
        cursor.execute("DELETE FROM grade_categories WHERE id = %s", (key,))
    # Every name is free first, so two categories can swap theirs
    cursor.execute("UPDATE grade_categories SET name = '#' || id WHERE class_id = %s", (class_id,))
    for order, category in enumerate(wanted, start=1):
        if category["id"] is None:
            _insert(cursor, class_id, order, category["name"], category["weight"], category["counting"])
        else:
            cursor.execute(
                "UPDATE grade_categories SET name = %s, weight = %s, counting = %s, display_order = %s WHERE id = %s",
                (category["name"], category["weight"], category["counting"], order, category["id"])
            )
    # The weight of attendance always needs a look at the grades, also if nobody gets another one
    is_attendance_changed = any(item["is_attendance"] and item["weight"] != saved[item["id"]]["weight"] for item in wanted)
    confirm_grades(cursor, class_id, before, data.get("token"), always=is_attendance_changed)
    _log(cursor, "change_categories", class_id, saved.values())


def merge_categories(cursor, class_id: int, data: dict):
    """Move everything of the categories from_ids into the one with into_id, and add their weights to it."""
    saved, into_id, from_ids = {category["id"]: category for category in read_categories(cursor, class_id)}, data.get("into_id"), data.get("from_ids")
    if not isinstance(from_ids, list) or not from_ids or not all(type(key) is int for key in [into_id, *from_ids]) or len({into_id, *from_ids}) != len(from_ids) + 1:
        raise ApiError("Choose the categories to merge.")
    if {into_id, *from_ids} - set(saved):
        raise ApiError("The categories were changed somewhere else. Refresh the page and try again.", 409, code="categories_changed")
    if any(saved[key]["is_attendance"] for key in (into_id, *from_ids)):
        raise ApiError("Attendance can't be merged with another category.", 409)
    name = read_text(data.get("name", saved[into_id]["name"]), "Category name", NAME_LENGTH)
    if any(name.lower() == category["name"].lower() for key, category in saved.items() if key not in (into_id, *from_ids)):
        raise ApiError(f"There is already a category named {name}.", 409, code="same_name")
    counting = data.get("counting", saved[into_id]["counting"])
    if counting not in COUNTING_NAMES:
        raise ApiError(f"Choose how the assessments in {name} count.")

    before = read_all_grades(cursor, class_id)
    cursor.execute("UPDATE assessments SET category_id = %s WHERE class_id = %s AND category_id = ANY(%s)", (into_id, class_id, from_ids))
    cursor.execute("DELETE FROM grade_categories WHERE class_id = %s AND id = ANY(%s)", (class_id, from_ids))
    cursor.execute(
        "UPDATE grade_categories SET name = %s, counting = %s, weight = %s WHERE id = %s",
        (name, counting, sum(saved[key]["weight"] for key in (into_id, *from_ids)), into_id)
    )
    confirm_grades(cursor, class_id, before, data.get("token"), always=True)
    _log(cursor, "merge_categories", class_id, saved.values())


def _log(cursor, action: str, class_id: int, old):
    texts = [describe(old), describe(read_categories(cursor, class_id))]
    if texts[0] != texts[1]:
        add_to_log(cursor, action, get_class_label(cursor, class_id), {"categories": texts})


# ---- The category of one assessment

def read_place(cursor, class_id: int, data: dict) -> dict:
    category_id, is_counted = data.get("category_id"), data.get("is_counted", True)
    if not isinstance(is_counted, bool):
        raise ApiError("Choose if this assessment counts.")
    cursor.execute("SELECT 1 FROM grade_categories WHERE id = %s AND class_id = %s AND NOT is_attendance", (category_id if type(category_id) is int else 0, class_id))
    if cursor.fetchone() is None:
        raise ApiError("Choose a category from the list.")
    return {"category_id": category_id, "is_counted": is_counted}


def log_place(cursor, class_id: int, title: str, old: dict, new: dict):
    """Log that an assessment was moved, or that it counts or not from now on."""
    names = {category["id"]: category["name"] for category in read_categories(cursor, class_id)}
    changes = {}
    if old["category_id"] != new["category_id"]:
        changes["category"] = [names[old["category_id"]], names[new["category_id"]]]
    if old["is_counted"] != new["is_counted"]:
        changes["is_counted"] = [old["is_counted"], new["is_counted"]]
    if changes:
        add_to_log(cursor, "change_assessment", f"{title} in {get_class_label(cursor, class_id)}", changes)
