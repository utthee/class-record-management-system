"""Attendance of a class. Every address has the class in it, so only its own teacher gets here, see utils/access.py."""
from flask import jsonify, request

from . import attendance_bp
from . import model
from .settings import save_settings
from ..utils.access import for_teachers


@attendance_bp.route("/api/classes/<int:class_id>/attendance", methods=["GET"])
@for_teachers
def get_attendance(class_id):
    return jsonify(model.get_attendance(class_id))


@attendance_bp.route("/api/classes/<int:class_id>/attendance/settings", methods=["PUT"])
@for_teachers
def change_settings(class_id):
    save_settings(class_id, request.get_json())
    return jsonify({"message": "Attendance settings saved"})


@attendance_bp.route("/api/classes/<int:class_id>/attendance/sessions", methods=["POST"])
@for_teachers
def add_session(class_id):
    return jsonify({"id": model.add_session(class_id, request.get_json())}), 201


@attendance_bp.route("/api/classes/<int:class_id>/attendance/sessions/<int:session_id>", methods=["PUT"])
@for_teachers
def edit_session(class_id, session_id):
    model.edit_session(class_id, session_id, request.get_json())
    return jsonify({"message": "Class day saved"})


@attendance_bp.route("/api/classes/<int:class_id>/attendance/sessions/<int:session_id>", methods=["DELETE"])
@for_teachers
def delete_session(class_id, session_id):
    model.delete_session(class_id, session_id)
    return jsonify({"message": "Class day deleted"})


@attendance_bp.route("/api/classes/<int:class_id>/attendance/sessions/<int:session_id>/marks", methods=["PUT"])
@for_teachers
def save_marks(class_id, session_id):
    return jsonify({"students": model.save_marks(class_id, session_id, request.get_json().get("marks"))})
