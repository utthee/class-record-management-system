from flask import jsonify, request

from . import students_bp
from . import model
from .new_students import CLASS_ROWS, check_rows, get_program_list, look_up, read_row, read_rows, save_students
from ..database import db_cursor
from ..utils.access import for_teachers, get_current_user_id
from ..utils.errors import ApiError


@students_bp.route("/api/classes/<int:class_id>/students", methods=["GET"])
@for_teachers
def students(class_id):
    return jsonify({"students": model.get_class_students(get_current_user_id(), class_id)})


@students_bp.route("/api/classes/<int:class_id>/students", methods=["POST"])
@for_teachers
def add_student(class_id):
    """Add a student who is in the system already."""
    student_number = request.get_json().get("student_number")
    if not isinstance(student_number, str) or not student_number.strip():
        raise ApiError("Student ID cannot be empty.")
    return jsonify(model.enroll_student(class_id, student_number.strip()))


@students_bp.route("/api/classes/<int:class_id>/enrollments/<int:enrollment_id>", methods=["DELETE"])
@for_teachers
def remove_student(class_id, enrollment_id):
    model.remove_from_class(class_id, enrollment_id)
    return jsonify({"success": True})


@students_bp.route("/api/classes/<int:class_id>/enrollments/<int:enrollment_id>", methods=["PUT"])
@for_teachers
def edit_enrollment(class_id, enrollment_id):
    model.set_joined_on(class_id, enrollment_id, request.get_json())
    return jsonify({"success": True})


# ---- A student. These check that the student is in a class of this teacher

@students_bp.route("/api/students/<int:student_id>", methods=["PUT"])
@for_teachers
def edit_student(student_id):
    model.edit_student(get_current_user_id(), student_id, request.get_json())
    return jsonify({"success": True})


@students_bp.route("/api/students/<int:student_id>/email_notice", methods=["DELETE"])
@for_teachers
def dismiss_email_notice(student_id):
    model.dismiss_email_notice(get_current_user_id(), student_id, request.get_json().get("email"))
    return jsonify({"success": True})


# ---- Students who may not be in the system yet, see new_students.py

@students_bp.route("/api/programs", methods=["GET"])
@for_teachers
def programs():
    return jsonify({"programs": get_program_list()})


@students_bp.route("/api/classes/<int:class_id>/students/lookup", methods=["GET"])
@for_teachers
def look_up_student(class_id):
    with db_cursor() as cursor:
        return jsonify(look_up(cursor, class_id, request.args.get("student_number")))


@students_bp.route("/api/classes/<int:class_id>/students/new", methods=["POST"])
@for_teachers
def create_student(class_id):
    data = request.get_json()
    row = read_row(data.get("student"))
    with db_cursor() as cursor:
        save_students(cursor, class_id, [row], get_current_user_id(), data.get("not_duplicates", []), only_new=True)
    return jsonify({"success": True}), 201


@students_bp.route("/api/classes/<int:class_id>/students/import/preview", methods=["POST"])
@for_teachers
def preview_import(class_id):
    rows = read_rows(request.get_json().get("rows"), CLASS_ROWS)
    with db_cursor() as cursor:
        return jsonify({"results": check_rows(cursor, class_id, rows)})


@students_bp.route("/api/classes/<int:class_id>/students/import", methods=["POST"])
@for_teachers
def import_students(class_id):
    data = request.get_json()
    rows = read_rows(data.get("rows"), CLASS_ROWS)
    with db_cursor() as cursor:
        results = save_students(cursor, class_id, rows, get_current_user_id(), data.get("not_duplicates", []))
    statuses = [result["status"] for result in results]
    return jsonify({"created": statuses.count("new"), "enrolled": statuses.count("new") + statuses.count("existing")})
