from flask import jsonify, request

from . import admin_bp
from . import model, programs, school_years, settings
from . import students as student_list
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


# ---- Programs and their outcomes. The code is in the body, because it may contain a slash.

@admin_bp.route("/api/admin/programs", methods=["GET"])
@for_admins
def get_programs():
    return jsonify({"programs": programs.get_programs()})


@admin_bp.route("/api/admin/programs", methods=["POST"])
@for_admins
def add_program():
    data = request.get_json()
    programs.add_program(data.get("code"), data.get("name"), data.get("outcomes"))
    return jsonify({"success": True}), 201


@admin_bp.route("/api/admin/programs", methods=["PUT"])
@for_admins
def rename_program():
    data = request.get_json()
    programs.rename_program(data.get("code"), data.get("name"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/programs", methods=["DELETE"])
@for_admins
def delete_program():
    programs.delete_program(request.get_json().get("code"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/program_outcomes", methods=["POST"])
@for_admins
def add_outcome():
    data = request.get_json()
    code = programs.add_outcome(data.get("program_code"), data)
    return jsonify({"success": True, "code": code}), 201


@admin_bp.route("/api/admin/program_outcomes/order", methods=["PUT"])
@for_admins
def order_outcomes():
    data = request.get_json()
    programs.order_outcomes(data.get("program_code"), data.get("ids"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/program_outcomes/<int:outcome_id>", methods=["PUT"])
@for_admins
def edit_outcome(outcome_id):
    programs.edit_outcome(outcome_id, request.get_json())
    return jsonify({"success": True})


@admin_bp.route("/api/admin/program_outcomes/<int:outcome_id>/status", methods=["PUT"])
@for_admins
def set_outcome_active(outcome_id):
    programs.set_outcome_active(outcome_id, request.get_json().get("is_active"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/program_outcomes/<int:outcome_id>", methods=["DELETE"])
@for_admins
def delete_outcome(outcome_id):
    programs.delete_outcome(outcome_id)
    return jsonify({"success": True})


@admin_bp.route("/api/admin/program_results", methods=["GET"])
@for_admins
def program_results():
    args = request.args
    return jsonify(programs.get_program_results(args.get("program"), args.get("academic_year"), args.get("semester")))


# ---- Students that teachers added, the official list, and duplicates

@admin_bp.route("/api/admin/students/review", methods=["GET"])
@for_admins
def get_review_list():
    return jsonify(student_list.get_review_list())


@admin_bp.route("/api/admin/students/review", methods=["PUT"])
@for_admins
def finish_review():
    student_list.finish_review(request.get_json())
    return jsonify({"success": True})


@admin_bp.route("/api/admin/students/import/preview", methods=["POST"])
@for_admins
def preview_student_list():
    return jsonify(student_list.preview_list(request.get_json().get("rows")))


@admin_bp.route("/api/admin/students/import", methods=["POST"])
@for_admins
def import_student_list():
    data = request.get_json()
    return jsonify(student_list.import_list(data.get("rows"), data.get("token")))


@admin_bp.route("/api/admin/students/merge/preview", methods=["POST"])
@for_admins
def preview_merge():
    return jsonify(student_list.preview_merge(request.get_json()))


@admin_bp.route("/api/admin/students/merge", methods=["POST"])
@for_admins
def merge_students():
    return jsonify(student_list.merge_students(request.get_json()))


# ---- Settings of the whole school

@admin_bp.route("/api/admin/grading_scale", methods=["GET"])
@for_admins
def get_grading_scale():
    return jsonify(settings.get_grading_scale())


@admin_bp.route("/api/admin/grading_scale", methods=["PUT"])
@for_admins
def change_default_scale():
    data = request.get_json()
    settings.change_default_scale(data.get("minimums"), data.get("saved_minimums"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/grading_scale/custom", methods=["PUT"])
@for_admins
def allow_custom_scales():
    settings.allow_custom_scales(request.get_json().get("can_customize"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/school_years", methods=["GET"])
@for_admins
def get_school_years():
    return jsonify(school_years.get_years())


@admin_bp.route("/api/admin/school_years", methods=["POST"])
@for_admins
def add_school_year():
    school_years.add_year(request.get_json().get("academic_year"))
    return jsonify({"success": True}), 201


@admin_bp.route("/api/admin/school_years", methods=["DELETE"])
@for_admins
def remove_school_year():
    school_years.remove_year(request.get_json().get("academic_year"))
    return jsonify({"success": True})
