from flask import request, jsonify
from . import std_bp
from .model import *
import csv
from io import StringIO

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
  return jsonify(get_student_by_id(student_id))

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

@std_bp.route("/api/import/preview", methods=["POST"])
@for_teachers
def api_import_preview():
  data = request.get_json()

  section = get_owned_section(data)
  student_ids = data.get("students", [])

  if not student_ids or len(student_ids) == 0:
    return jsonify({"error": "CSV contains no student IDs"}), 400


  student_ids = [sid for sid in student_ids if sid and sid.lower() != "student_id"]

  if len(student_ids) == 0:
    return jsonify({"error": "CSV contains no valid student IDs"}), 400

  viable, already_enrolled, non_existent = viable_students(student_ids, *section)

  return jsonify({
      "viable_data": get_viable_students_data(viable),
      "non_viable": non_existent + already_enrolled,
      "already_enrolled": already_enrolled,
      "non_existent": non_existent
  })



@std_bp.route("/api/import/student", methods=["POST"])
@for_teachers
def api_import_student():
  section = get_owned_section(request.args)

  if "file" not in request.files:
    return jsonify({"error": "No file uploaded"}), 400

  file = request.files["file"]

  if not file.filename.endswith(".csv"):
    return jsonify({"error": "File must be CSV"}), 400

  if file.filename == "":
    return jsonify({"error": "No file selected"}), 400

  file_contents = file.stream.read().decode("utf-8")
  csv_reader = csv.DictReader(StringIO(file_contents))

  if not csv_reader.fieldnames:
    return jsonify({"error": "CSV file is empty"}), 400

  if "student_id" not in csv_reader.fieldnames:
    return jsonify({"error": "CSV must contain a 'student_id' column"}), 400

  student_ids = []
  for row in csv_reader:
    sid = row.get("student_id", "").strip()
    if sid:
      student_ids.append(sid)

  if len(student_ids) == 0:
    return jsonify({"error": "CSV contains no student IDs"}), 400

  viable, already_enrolled, non_existent = viable_students(student_ids, *section)

  viable_data = get_viable_students_data(viable)

  enroll_by_import(viable, *section)

  return jsonify({
      "viable_data": viable_data,
      "non_viable": non_existent + already_enrolled,
      "already_enrolled": already_enrolled,
      "non_existent": non_existent
  })
