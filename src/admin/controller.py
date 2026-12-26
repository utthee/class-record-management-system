from flask import jsonify, request

from . import admin_bp
from . import model
from ..utils.access import for_admins


@admin_bp.route("/api/admin/users", methods=["GET"])
@for_admins
def users():
    return jsonify({"users": model.get_users()})


@admin_bp.route("/api/admin/users", methods=["POST"])
@for_admins
def add_teacher():
    data = request.get_json()
    user = model.add_teacher(data.get("email"), data.get("faculty_id"), data.get("department"))
    return jsonify({"user": user}), 201


@admin_bp.route("/api/admin/users/<int:user_id>/status", methods=["PUT"])
@for_admins
def change_status(user_id):
    return jsonify({"user": model.change_status(user_id, request.get_json().get("status"))})


@admin_bp.route("/api/admin/users/<int:user_id>/role", methods=["PUT"])
@for_admins
def change_role(user_id):
    return jsonify({"user": model.change_role(user_id, request.get_json().get("role"))})


@admin_bp.route("/api/admin/users/<int:user_id>/details", methods=["PUT"])
@for_admins
def change_details(user_id):
    data = request.get_json()
    return jsonify({"user": model.change_details(user_id, data.get("faculty_id"), data.get("department"))})


@admin_bp.route("/api/admin/students", methods=["GET"])
@for_admins
def shared_students():
    return jsonify(model.get_shared_students(request.args.get("search", "")))


@admin_bp.route("/api/admin/students", methods=["PUT"])
@for_admins
def correct_student():
    data = request.get_json()
    model.correct_shared_student(data.get("originalId"), data, data.get("confirm_email"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/log", methods=["GET"])
@for_admins
def change_log():
    return jsonify(model.get_log(request.args.get("before", type=int)))
