from flask import jsonify, request

from . import assessments_bp
from . import model
from .categories import merge_categories, save_categories
from ..utils.access import for_teachers
from ..utils.errors import ApiError
from ..utils.validation import read_date, read_max_score, read_text


def _start_with_capital(text: str) -> str:
    """The rest stays as it was typed, such as SQL. get_class_grades needs titles that never start with a small letter."""
    return text[0].upper() + text[1:]


def _read_assessment(data) -> tuple[dict, list[int]]:
    """Read and check the fields shared by the add and edit forms."""
    outcomes = data.get("learning_outcome_ids", [])
    if not isinstance(outcomes, list) or not all(type(outcome_id) is int for outcome_id in outcomes):
        raise ApiError("Choose a learning outcome from the list.")
    return {
        "title": _start_with_capital(read_text(data.get("title"), "Title", 100)),
        "date_given": read_date(data.get("date_given")),
        "description": _start_with_capital(read_text(data.get("description"), "Description", 128)),
        "max_score": read_max_score(data.get("max_score")),
        "type": read_text(data.get("type"), "Type", 50).title(),
    }, outcomes


@assessments_bp.route("/api/classes/<int:class_id>/assessments", methods=["GET"])
@for_teachers
def assessments(class_id):
    return jsonify(model.get_assessments(class_id))


@assessments_bp.route("/api/classes/<int:class_id>/assessments", methods=["POST"])
@for_teachers
def add_assessment(class_id):
    data = request.get_json()
    model.add_assessment(class_id, *_read_assessment(data), data)
    return jsonify({"message": "Assessment added successfully"})


@assessments_bp.route("/api/classes/<int:class_id>/assessments/<int:assessment_id>", methods=["PUT"])
@for_teachers
def edit_assessment(class_id, assessment_id):
    data = request.get_json()
    model.edit_assessment(class_id, assessment_id, *_read_assessment(data), data)
    return jsonify({"message": "Assessment updated successfully"})


@assessments_bp.route("/api/classes/<int:class_id>/assessments/<int:assessment_id>", methods=["DELETE"])
@for_teachers
def delete_assessment(class_id, assessment_id):
    model.delete_assessment(class_id, assessment_id)
    return jsonify({"message": "Assessment deleted successfully"})


# ---- Categories. See categories.py

@assessments_bp.route("/api/classes/<int:class_id>/categories", methods=["PUT"])
@for_teachers
def change_categories(class_id):
    model.change_categories(class_id, save_categories, request.get_json())
    return jsonify({"message": "Categories saved"})


@assessments_bp.route("/api/classes/<int:class_id>/categories/merge", methods=["POST"])
@for_teachers
def merge_class_categories(class_id):
    model.change_categories(class_id, merge_categories, request.get_json())
    return jsonify({"message": "Categories merged"})
