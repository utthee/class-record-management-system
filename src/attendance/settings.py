"""
The attendance settings of a class: what Late counts, the absence limit, and if attendance counts in the
grade. It counts through one category with is_attendance, so its weight follows the rules of every category.
"""
from decimal import Decimal

from ..assessments.categories import confirm_grades, describe, read_all_grades, show_percent
from ..database import db_cursor
from ..grades.class_grades import get_class_label, lock_class, read_categories
from ..grades.grade_rules import EQUALLY
from ..grades.grading_scale import plain
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from ..utils.validation import read_weight
from .attendance_rules import CATEGORY_NAME
from .model import read_settings

LARGEST_LIMIT = 365


def _read_late(value) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100 or Decimal(str(value)) != round(Decimal(str(value)), 2):
        raise ApiError("Late must be a number from 0 to 100, with up to two decimals.")
    return Decimal(str(value))


def _read_limit(value) -> int | None:
    if value is not None and (type(value) is not int or not 1 <= value <= LARGEST_LIMIT):
        raise ApiError(f"The absence limit must be a whole number from 1 to {LARGEST_LIMIT}, or empty.")
    return value


def save_settings(class_id: int, data: dict):
    """
    late_percent, absence_limit and weight. What is left out stays as it is. The weight is None while
    attendance does not count. With keep_total, the other categories change evenly, so that the total of all
    weights stays the same. If a change affects grades, the teacher sees the old and new ones first.
    """
    keep_total = data.get("keep_total", False)
    if not isinstance(keep_total, bool):
        raise ApiError("Choose if the other weights change.")
    with db_cursor() as cursor:
        lock_class(cursor, class_id, exclusive=True)
        old, before = read_settings(cursor, class_id), read_all_grades(cursor, class_id)
        categories = read_categories(cursor, class_id)
        category = next((item for item in categories if item["is_attendance"]), None)
        old_weight = category and category["weight"]
        late = _read_late(data["late_percent"]) if "late_percent" in data else old["late_percent"]
        limit = _read_limit(data["absence_limit"]) if "absence_limit" in data else old["absence_limit"]
        weight = old_weight if "weight" not in data else None if data["weight"] is None else read_weight(data["weight"], CATEGORY_NAME, old_weight)

        cursor.execute("UPDATE classes SET late_percent = %s, absence_limit = %s WHERE id = %s AND (late_percent, absence_limit) IS DISTINCT FROM (%s, %s)",
                       (late, limit, class_id, late, limit))
        if weight != old_weight:
            _save_weight(cursor, class_id, categories, category, weight, keep_total)
        if weight != old_weight or (late != old["late_percent"] and category):
            confirm_grades(cursor, class_id, before, data.get("token"), always=True)

        changes = {
            "late_value": [f"{plain(old['late_percent'])}%", f"{plain(late)}%"], "absence_limit": [old["absence_limit"], limit],
            "attendance_weight": ["off" if value is None else show_percent(value) for value in (old_weight, weight)],
            "categories": [describe(categories), describe(read_categories(cursor, class_id))],
        }
        changes = {field: values for field, values in changes.items() if values[0] != values[1]}
        if changes:
            add_to_log(cursor, "change_attendance", get_class_label(cursor, class_id), changes)


def _save_weight(cursor, class_id: int, categories: list[dict], category: dict | None, weight, keep_total: bool):
    others = [item for item in categories if not item["is_attendance"]]
    total, used = sum(item["weight"] for item in categories), sum(item["weight"] for item in others)
    if keep_total:
        used = total - (weight or 0)
        if used <= 0:
            raise ApiError("This leaves nothing for the other categories. Choose a lower weight.", code="over_100")
        _spread(cursor, others, used)
    if used + (weight or 0) > max(1, total):
        raise ApiError(
            f"The other categories already use {show_percent(used)}, so there is no room for {show_percent(weight)}. Lower their weights first, or let the app lower them evenly.",
            code="over_100"
        )
    if weight is None:
        cursor.execute("DELETE FROM grade_categories WHERE id = %s", (category["id"],))
    elif category:
        cursor.execute("UPDATE grade_categories SET weight = %s WHERE id = %s", (weight, category["id"]))
    else:
        if any(item["name"].lower() == CATEGORY_NAME.lower() for item in others):
            raise ApiError(
                f"This class already has a category named {CATEGORY_NAME}. Rename it, or remove it if this one replaces it, so attendance does not count twice.",
                409, code="same_name"
            )
        cursor.execute(
            "INSERT INTO grade_categories (class_id, name, weight, counting, display_order, is_attendance) "
            "SELECT %s, %s, %s, %s, COALESCE(max(display_order), 0) + 1, true FROM grade_categories WHERE class_id = %s",
            (class_id, CATEGORY_NAME, weight, EQUALLY, class_id)
        )


def _spread(cursor, others: list[dict], total: Decimal):
    """Give the other categories this total, in the same proportions. The largest one takes the rest of the rounding."""
    used = sum(item["weight"] for item in others)
    new = {item["id"]: max(round(item["weight"] * total / used, 4), Decimal("0.0001")) for item in others}
    largest = max(new, key=new.get)
    new[largest] += total - sum(new.values())
    if new[largest] <= 0:
        raise ApiError("This leaves nothing for the other categories. Choose a lower weight.", code="over_100")
    for key, weight in new.items():
        cursor.execute("UPDATE grade_categories SET weight = %s WHERE id = %s", (weight, key))
