from flask import jsonify, request

from . import admin_bp
from . import accounts, catalog, catalog_review, change_log, courses, departments, merge_courses, programs, school_years, settings, shared_students
from . import students as student_list
from ..classes.class_fields import read_semester
from ..utils.access import for_admins


@admin_bp.route("/api/admin/users", methods=["GET"])
@for_admins
def users():
    return jsonify({"users": accounts.get_users()})


@admin_bp.route("/api/admin/users", methods=["POST"])
@for_admins
def add_teacher():
    data = request.get_json()
    user = accounts.add_teacher(data.get("email"), data.get("faculty_id"), data.get("department_id"))
    return jsonify({"user": user}), 201


@admin_bp.route("/api/admin/users/<int:user_id>/status", methods=["PUT"])
@for_admins
def change_status(user_id):
    return jsonify({"user": accounts.change_status(user_id, request.get_json().get("status"))})


@admin_bp.route("/api/admin/users/<int:user_id>/role", methods=["PUT"])
@for_admins
def change_role(user_id):
    return jsonify({"user": accounts.change_role(user_id, request.get_json().get("role"))})


@admin_bp.route("/api/admin/users/<int:user_id>/details", methods=["PUT"])
@for_admins
def change_details(user_id):
    data = request.get_json()
    return jsonify({"user": accounts.change_details(user_id, data.get("faculty_id"), data.get("department_id"))})


@admin_bp.route("/api/admin/students", methods=["GET"])
@for_admins
def get_shared_students():
    return jsonify(shared_students.get_shared_students(request.args.get("search", "")))


@admin_bp.route("/api/admin/students/<int:student_id>", methods=["PUT"])
@for_admins
def correct_student(student_id):
    data = request.get_json()
    shared_students.correct_shared_student(student_id, data, data.get("confirm_email"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/log", methods=["GET"])
@for_admins
def get_change_log():
    return jsonify(change_log.get_log(request.args.get("before", type=int)))


# ---- Programs, general education (GE) and their outcomes. Without a program_id, an outcome is one of GE

@admin_bp.route("/api/admin/programs", methods=["GET"])
@for_admins
def get_programs():
    return jsonify({"programs": programs.get_programs()})


@admin_bp.route("/api/admin/programs", methods=["POST"])
@for_admins
def add_program():
    data = request.get_json()
    return jsonify({"id": programs.add_program(data.get("code"), data.get("name"), data.get("outcomes"))}), 201


@admin_bp.route("/api/admin/programs/<int:program_id>/setup", methods=["POST"])
@for_admins
def set_up_program(program_id):
    data = request.get_json()
    programs.set_up_program(program_id, data.get("name"), data.get("outcomes"))
    return jsonify({"id": program_id})


@admin_bp.route("/api/admin/programs/<int:program_id>", methods=["PUT"])
@for_admins
def edit_program(program_id):
    programs.edit_program(program_id, request.get_json())
    return jsonify({"success": True})


@admin_bp.route("/api/admin/programs/<int:program_id>", methods=["DELETE"])
@for_admins
def delete_program(program_id):
    programs.delete_program(program_id)
    return jsonify({"success": True})


@admin_bp.route("/api/admin/general_education", methods=["GET"])
@for_admins
def general_education():
    return jsonify(programs.get_general_education())


@admin_bp.route("/api/admin/outcomes", methods=["POST"])
@for_admins
def add_outcome():
    data = request.get_json()
    return jsonify({"code": programs.add_outcome(programs.read_group(data.get("program_id")), data)}), 201


@admin_bp.route("/api/admin/outcomes/order", methods=["PUT"])
@for_admins
def order_outcomes():
    data = request.get_json()
    programs.order_outcomes(programs.read_group(data.get("program_id")), data.get("ids"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/outcomes/<int:outcome_id>", methods=["PUT"])
@for_admins
def edit_outcome(outcome_id):
    programs.edit_outcome(outcome_id, request.get_json())
    return jsonify({"success": True})


@admin_bp.route("/api/admin/outcomes/<int:outcome_id>/status", methods=["PUT"])
@for_admins
def set_outcome_active(outcome_id):
    programs.set_outcome_active(outcome_id, request.get_json().get("is_active"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/outcomes/<int:outcome_id>", methods=["DELETE"])
@for_admins
def delete_outcome(outcome_id):
    programs.delete_outcome(outcome_id)
    return jsonify({"success": True})


def _read_term() -> tuple:
    year, semester = request.args.get("academic_year"), request.args.get("semester")
    return (year, read_semester(semester)) if year else (None, None)


@admin_bp.route("/api/admin/programs/<int:program_id>/results", methods=["GET"])
@for_admins
def program_results(program_id):
    return jsonify(programs.get_results(program_id, *_read_term()))


@admin_bp.route("/api/admin/general_education/results", methods=["GET"])
@for_admins
def general_education_results():
    return jsonify(programs.get_results(None, *_read_term(), only_program_id=request.args.get("program_id", type=int)))


# ---- Courses

@admin_bp.route("/api/admin/courses", methods=["GET"])
@for_admins
def get_courses():
    return jsonify(courses.get_courses(request.args.get("search", ""), request.args.get("show")))


@admin_bp.route("/api/admin/courses", methods=["POST"])
@for_admins
def add_course():
    return jsonify({"id": courses.save_course(None, request.get_json())}), 201


@admin_bp.route("/api/admin/courses/<int:course_id>", methods=["GET"])
@for_admins
def get_course(course_id):
    return jsonify(courses.get_course(course_id))


@admin_bp.route("/api/admin/courses/<int:course_id>", methods=["PUT"])
@for_admins
def edit_course(course_id):
    return jsonify({"id": courses.save_course(course_id, request.get_json())})


@admin_bp.route("/api/admin/courses/<int:course_id>", methods=["DELETE"])
@for_admins
def delete_course(course_id):
    courses.delete_course(course_id)
    return jsonify({"success": True})


@admin_bp.route("/api/admin/courses/<int:course_id>/class_names", methods=["PUT"])
@for_admins
def use_course_name(course_id):
    courses.use_course_name(course_id, request.get_json().get("class_ids"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/courses/<int:course_id>/learning_outcomes", methods=["PUT"])
@for_admins
def save_default_outcomes(course_id):
    data = request.get_json()
    courses.save_default_outcomes(course_id, data.get("learning_outcomes"), data.get("saved_outcomes"))
    return jsonify({"success": True})


@admin_bp.route("/api/admin/courses/<int:course_id>/programs", methods=["POST"])
@for_admins
def link_course(course_id):
    return jsonify({"id": courses.add_program_link(course_id, request.get_json())}), 201


@admin_bp.route("/api/admin/courses/<int:course_id>/programs/<int:link_id>", methods=["PUT"])
@for_admins
def edit_course_link(course_id, link_id):
    courses.edit_program_link(course_id, link_id, request.get_json())
    return jsonify({"success": True})


@admin_bp.route("/api/admin/courses/<int:course_id>/programs/<int:link_id>", methods=["DELETE"])
@for_admins
def unlink_course(course_id, link_id):
    courses.remove_program_link(course_id, link_id)
    return jsonify({"success": True})


@admin_bp.route("/api/admin/courses/merge/preview", methods=["POST"])
@for_admins
def preview_course_merge():
    return jsonify(merge_courses.preview_merge(request.get_json()))


@admin_bp.route("/api/admin/courses/merge", methods=["POST"])
@for_admins
def merge_two_courses():
    return jsonify(merge_courses.merge_courses(request.get_json()))


# ---- Colleges and departments

@admin_bp.route("/api/admin/departments", methods=["GET"])
@for_admins
def get_departments():
    return jsonify(departments.get_departments())


@admin_bp.route("/api/admin/departments", methods=["POST"])
@for_admins
def add_department():
    data = request.get_json()
    return jsonify({"id": departments.save_department(None, data.get("name"), data.get("college_id"))}), 201


@admin_bp.route("/api/admin/departments/<int:department_id>", methods=["PUT"])
@for_admins
def edit_department(department_id):
    data = request.get_json()
    return jsonify({"id": departments.save_department(department_id, data.get("name"), data.get("college_id"))})


@admin_bp.route("/api/admin/departments/<int:department_id>", methods=["DELETE"])
@for_admins
def delete_department(department_id):
    departments.delete_department(department_id)
    return jsonify({"success": True})


@admin_bp.route("/api/admin/colleges", methods=["POST"])
@for_admins
def add_college():
    data = request.get_json()
    return jsonify({"id": departments.save_college(None, data.get("code"), data.get("name"))}), 201


@admin_bp.route("/api/admin/colleges/<int:college_id>", methods=["PUT"])
@for_admins
def edit_college(college_id):
    data = request.get_json()
    return jsonify({"id": departments.save_college(college_id, data.get("code"), data.get("name"))})


@admin_bp.route("/api/admin/colleges/<int:college_id>", methods=["DELETE"])
@for_admins
def delete_college(college_id):
    departments.delete_college(college_id)
    return jsonify({"success": True})


# ---- The catalog of the school

@admin_bp.route("/api/admin/catalog/preview", methods=["POST"])
@for_admins
def preview_catalog():
    return jsonify(catalog.preview_catalog(request.get_json()))


@admin_bp.route("/api/admin/catalog/import", methods=["POST"])
@for_admins
def import_catalog():
    return jsonify(catalog.import_catalog(request.get_json()))


@admin_bp.route("/api/admin/catalog/review", methods=["GET"])
@for_admins
def get_catalog_review():
    return jsonify(catalog_review.get_review())


@admin_bp.route("/api/admin/catalog/approve", methods=["POST"])
@for_admins
def approve_catalog():
    return jsonify(catalog_review.approve(request.get_json()))


# ---- Students that teachers added, the official list, and duplicates

@admin_bp.route("/api/admin/students/review", methods=["GET"])
@for_admins
def get_review_list():
    return jsonify(student_list.get_review_list())


@admin_bp.route("/api/admin/students/<int:student_id>/review", methods=["PUT"])
@for_admins
def finish_review(student_id):
    student_list.finish_review(student_id, request.get_json())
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
