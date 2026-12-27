from flask import jsonify, request

from . import asmt_bp
from . import model
from ..utils.access import for_teachers
from ..utils.errors import ApiError
from ..utils.validation import read_date, read_max_score, read_share, read_text


def _read_assessment(data) -> tuple[dict, list[int]]:
    """Read and check the fields shared by the add and edit forms."""
    outcomes = data.get("learning_outcome_ids", [])
    if not isinstance(outcomes, list) or not all(type(outcome_id) is int for outcome_id in outcomes):
        raise ApiError("Choose a learning outcome from the list.")
    return {
        "title": read_text(data.get("title"), "Title", 100).title(),
        "date_given": read_date(data.get("date_given")),
        "description": read_text(data.get("description"), "Description", 128).capitalize(),
        "max_score": read_max_score(data.get("max_score")),
        "type": read_text(data.get("type"), "Type", 50).title(),
        "weight": read_share(data.get("weight"), "Weight"),
    }, outcomes


@asmt_bp.route("/api/classes/<int:class_id>/assessments", methods=["GET"])
@for_teachers
def assessments(class_id):
    return jsonify(model.get_assessments(class_id))


@asmt_bp.route("/api/classes/<int:class_id>/assessments", methods=["POST"])
@for_teachers
def add_assessment(class_id):
    model.add_assessment(class_id, *_read_assessment(request.get_json()))
    return jsonify({"message": "Assessment added successfully"})


@asmt_bp.route("/api/classes/<int:class_id>/assessments/<int:assessment_id>", methods=["PUT"])
@for_teachers
def edit_assessment(class_id, assessment_id):
    model.edit_assessment(class_id, assessment_id, *_read_assessment(request.get_json()))
    return jsonify({"message": "Assessment updated successfully"})


@asmt_bp.route("/api/classes/<int:class_id>/assessments/<int:assessment_id>", methods=["DELETE"])
@for_teachers
def delete_assessment(class_id, assessment_id):
    model.delete_assessment(class_id, assessment_id)
    return jsonify({"message": "Assessment deleted successfully"})
