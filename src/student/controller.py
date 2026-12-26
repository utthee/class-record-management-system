from flask import request, jsonify
from . import std_bp
from .model import *
from .new_students import CLASS_ROWS, check_rows, get_program_list, look_up, public, read_row, read_rows, save_students

from src.database import db_cursor
from src.utils.access import for_teachers, get_owned_section
from src.utils.errors import ApiError
from src.utils.general import get_current_user_id

@std_bp.route("/api/students", methods=['GET'])
@for_teachers
def students():
  section = get_owned_section(request.args)
  return jsonify({"students": get_section_students(get_current_user_id(), *section)})

@std_bp.route("/api/add/student", methods=['POST'])
@for_teachers
def add_students():
  section = get_owned_section(request.args)
  student_id = (request.get_json().get("student_id") or "").strip()
  if not student_id:
    raise ApiError("Student ID cannot be empty.")

  enroll_student(student_id, *section)
  # Only the name and ID, because the teacher confirmed nothing else
  return jsonify(public(get_student_by_id(student_id)))

@std_bp.route("/api/unenroll", methods=["POST"])
@for_teachers
def api_unenroll_student():
  data = request.get_json()
  section = get_owned_section(data)
  unenroll_student(data.get("student_id"), *section)
  return jsonify({"success": True})

@std_bp.route("/api/edit/student", methods=["POST"])
@for_teachers
def api_edit_student():
  data = request.get_json()
  edit_student(get_current_user_id(), data.get("originalId"), data)
  return jsonify({"success": True})

@std_bp.route("/api/student/email_notice/dismiss", methods=["POST"])
@for_teachers
def api_dismiss_email_notice():
  data = request.get_json()
  dismiss_email_notice(get_current_user_id(), data.get("student_id"), data.get("email"))
  return jsonify({"success": True})

# ---- Students who may not be in the system yet, see new_students.py

@std_bp.route("/api/programs", methods=["GET"])
@for_teachers
def api_programs():
  return jsonify({"programs": get_program_list()})

@std_bp.route("/api/student/lookup", methods=["GET"])
@for_teachers
def api_look_up_student():
  section = get_owned_section(request.args)
  with db_cursor() as cursor:
    return jsonify(look_up(cursor, section, request.args.get("student_id")))

@std_bp.route("/api/student/create", methods=["POST"])
@for_teachers
def api_create_student():
  data = request.get_json()
  section = get_owned_section(data)
  row = read_row(data.get("student"))
  with db_cursor() as cursor:
    if look_up(cursor, section, row["student_id"])["status"] != "new":
      raise ApiError("A student with this ID already exists.", 409, code="just_added")
    save_students(cursor, section, [row], get_current_user_id(), data.get("not_duplicates", []))
  return jsonify({"success": True}), 201

@std_bp.route("/api/import/preview", methods=["POST"])
@for_teachers
def api_import_preview():
  data = request.get_json()
  section = get_owned_section(data)
  rows = read_rows(data.get("rows"), CLASS_ROWS)
  with db_cursor() as cursor:
    return jsonify({"results": check_rows(cursor, section, rows)})

@std_bp.route("/api/import/student", methods=["POST"])
@for_teachers
def api_import_student():
  data = request.get_json()
  section = get_owned_section(data)
  rows = read_rows(data.get("rows"), CLASS_ROWS)
  with db_cursor() as cursor:
    results = save_students(cursor, section, rows, get_current_user_id(), data.get("not_duplicates", []))
  statuses = [result["status"] for result in results]
  return jsonify({"created": statuses.count("new"), "enrolled": statuses.count("new") + statuses.count("existing")})
