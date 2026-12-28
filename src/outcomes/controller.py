"""
The outcomes of a class. Learning outcomes have targets, and support program outcomes (POs) and the
outcomes of general education (GE).
"""
from flask import jsonify, request

from . import outcomes_bp
from .class_outcomes import get_class_outcomes, set_link
from .targets import set_class_target, set_outcome_target, set_targets
from ..utils.access import for_teachers
from ..utils.errors import ApiError


@outcomes_bp.route("/api/classes/<int:class_id>/targets", methods=["PUT"])
@for_teachers
def change_targets(class_id):
    data = request.get_json()
    set_targets(class_id, data.get("target"), data.get("learning_outcomes"))
    return jsonify({"message": "Targets saved"})


@outcomes_bp.route("/api/classes/<int:class_id>/target", methods=["PUT"])
@for_teachers
def change_class_target(class_id):
    set_class_target(class_id, request.get_json().get("target"))
    return jsonify({"message": "Target saved"})


@outcomes_bp.route("/api/classes/<int:class_id>/learning_outcomes/<int:learning_outcome_id>/target", methods=["PUT"])
@for_teachers
def change_outcome_target(class_id, learning_outcome_id):
    data = request.get_json()
    if "target" not in data:
        raise ApiError("The target is missing from the request.")
    set_outcome_target(class_id, learning_outcome_id, data["target"])
    return jsonify({"message": "Target saved"})


@outcomes_bp.route("/api/classes/<int:class_id>/outcomes", methods=["GET"])
@for_teachers
def class_outcomes(class_id):
    return jsonify(get_class_outcomes(class_id))


@outcomes_bp.route("/api/classes/<int:class_id>/learning_outcomes/<int:learning_outcome_id>/links/<int:outcome_id>", methods=["PUT"])
@for_teachers
def link_outcome(class_id, learning_outcome_id, outcome_id):
    set_link(class_id, learning_outcome_id, outcome_id, request.get_json().get("is_linked"))
    return jsonify({"message": "Link saved"})
