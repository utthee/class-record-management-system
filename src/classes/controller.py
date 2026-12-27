"""
Classes. A route with class_id in its address is only reached by the teacher of that class, see
check_access.
"""
from flask import jsonify, request

from . import classes_bp
from . import model, outcomes
from .courses import get_courses
from .deleted import delete_class, get_contents, get_deleted_classes, restore_class
from ..utils.access import for_deleted_classes, for_teachers
from ..utils.categories import merge_categories, save_categories
from ..utils.errors import ApiError
from ..utils.general import get_current_user_id, read_semester
from ..utils.grading_scale import preview_scale, save_scale
from ..utils.school_years import current_year, get_school_years
from ..utils.targets import set_class_target, set_outcome_target
from ..utils.validation import read_text


@classes_bp.route("/api/classes", methods=["GET"])
@for_teachers
def classes():
    return jsonify({"classes": model.get_classes(get_current_user_id())})


@classes_bp.route("/api/school_years", methods=["GET"])
@for_teachers
def school_years():
    return jsonify({"academic_years": get_school_years(), "current_year": current_year()})


@classes_bp.route("/api/courses", methods=["GET"])
@for_teachers
def courses():
    return jsonify({"courses": get_courses()})


def _read_form(data) -> dict:
    return {
        "data": data,
        "section_code": read_text(data.get("section_code"), "Section", 20),
        "semester": read_semester(data.get("semester")),
        "learning_outcomes": model.read_learning_outcomes(data.get("learning_outcomes")),
    }


@classes_bp.route("/api/classes", methods=["POST"])
@for_teachers
def add_class():
    class_id = model.add_class(get_current_user_id(), **_read_form(request.get_json()))
    return jsonify({"id": class_id, "message": "Class created"}), 201


@classes_bp.route("/api/classes/find", methods=["GET"])
@for_teachers
def find_class():
    """For links from before classes had an ID."""
    args = request.args
    class_id = model.find_class(
        get_current_user_id(), args.get("academic_year"), read_semester(args.get("semester")), args.get("section_code"), args.get("course_code")
    )
    return jsonify({"id": class_id})


@classes_bp.route("/api/classes/deleted", methods=["GET"])
@for_teachers
def deleted_classes():
    return jsonify({"classes": get_deleted_classes(get_current_user_id())})


@classes_bp.route("/api/classes/<int:class_id>", methods=["GET"])
@for_teachers
def class_details(class_id):
    return jsonify(model.get_class(class_id))


@classes_bp.route("/api/classes/<int:class_id>", methods=["PUT"])
@for_teachers
def edit_class(class_id):
    model.edit_class(get_current_user_id(), class_id, **_read_form(request.get_json()))
    return jsonify({"message": "Class saved"})


@classes_bp.route("/api/classes/<int:class_id>", methods=["DELETE"])
@for_teachers
def remove_class(class_id):
    delete_class(class_id, request.get_json().get("typed_section_code"))
    return jsonify({"message": "Class deleted"})


@classes_bp.route("/api/classes/<int:class_id>/restore", methods=["POST"])
@for_teachers
@for_deleted_classes
def restore(class_id):
    restore_class(class_id)
    return jsonify({"message": "Class restored"})


@classes_bp.route("/api/classes/<int:class_id>/duplicate", methods=["POST"])
@for_teachers
def duplicate_class(class_id):
    data = request.get_json()
    new_id, message = model.duplicate_class(
        get_current_user_id(), class_id, read_text(data.get("section_code"), "Section", 20),
        data.get("academic_year"), read_semester(data.get("semester")), bool(data.get("include_assessments"))
    )
    return jsonify({"id": new_id, "message": message}), 201


@classes_bp.route("/api/classes/<int:class_id>/contents", methods=["GET"])
@for_teachers
def class_contents(class_id):
    return jsonify(get_contents(class_id))


@classes_bp.route("/api/classes/<int:class_id>/target", methods=["PUT"])
@for_teachers
def change_class_target(class_id):
    set_class_target(class_id, request.get_json().get("target"))
    return jsonify({"message": "Target saved"})


@classes_bp.route("/api/classes/<int:class_id>/grading_scale/preview", methods=["POST"])
@for_teachers
def preview_grading_scale(class_id):
    return jsonify(preview_scale(class_id, request.get_json().get("minimums")))


@classes_bp.route("/api/classes/<int:class_id>/grading_scale", methods=["PUT"])
@for_teachers
def change_grading_scale(class_id):
    data = request.get_json()
    return jsonify({"changed": save_scale(class_id, data.get("minimums"), data.get("token"))})


# ---- Categories. See utils/categories.py

@classes_bp.route("/api/classes/<int:class_id>/categories", methods=["PUT"])
@for_teachers
def change_categories(class_id):
    model.change_categories(class_id, save_categories, request.get_json())
    return jsonify({"message": "Categories saved"})


@classes_bp.route("/api/classes/<int:class_id>/categories/merge", methods=["POST"])
@for_teachers
def merge_class_categories(class_id):
    model.change_categories(class_id, merge_categories, request.get_json())
    return jsonify({"message": "Categories merged"})


# ---- Learning outcomes, and the outcomes that they support

@classes_bp.route("/api/classes/<int:class_id>/learning_outcomes/<int:learning_outcome_id>", methods=["DELETE"])
@for_teachers
def remove_learning_outcome(class_id, learning_outcome_id):
    model.delete_learning_outcome(class_id, learning_outcome_id)
    return jsonify({"message": "Learning outcome deleted"})


@classes_bp.route("/api/classes/<int:class_id>/learning_outcomes/<int:learning_outcome_id>/target", methods=["PUT"])
@for_teachers
def change_outcome_target(class_id, learning_outcome_id):
    data = request.get_json()
    if "target" not in data:
        raise ApiError("The target is missing from the request.")
    set_outcome_target(class_id, learning_outcome_id, data["target"])
    return jsonify({"message": "Target saved"})


@classes_bp.route("/api/classes/<int:class_id>/outcomes", methods=["GET"])
@for_teachers
def class_outcomes(class_id):
    return jsonify(outcomes.get_class_outcomes(class_id))


@classes_bp.route("/api/classes/<int:class_id>/learning_outcomes/<int:learning_outcome_id>/links/<int:outcome_id>", methods=["PUT"])
@for_teachers
def link_outcome(class_id, learning_outcome_id, outcome_id):
    outcomes.set_link(class_id, learning_outcome_id, outcome_id, request.get_json().get("is_linked"))
    return jsonify({"message": "Link saved"})
