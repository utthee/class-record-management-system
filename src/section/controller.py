from flask import jsonify, request
from . import sec_bp
from .deleted import delete_section, get_contents, get_deleted_sections, restore_section
from .model import *
from .program_outcomes import get_class_outcomes, set_link
from src.utils.access import for_teachers, get_owned_section, read_section
from src.utils.errors import ApiError
from src.utils.general import get_current_user_id, convert_semester_value
from src.utils.grading_scale import preview_scale, save_scale
from src.utils.school_years import current_year, get_school_years
from src.utils.targets import set_class_target, set_outcome_target
from src.utils.validation import read_text

@sec_bp.route("/api/section", methods=['GET'])
@for_teachers
def section():
    subject_list = get_all_sections(get_current_user_id())
    return jsonify({"subjects":subject_list})

@sec_bp.route("/api/section/academic_years", methods=['GET'])
@for_teachers
def academic_years():
    return jsonify({"academic_years": get_school_years(), "current_year": current_year()})

@sec_bp.route("/api/section", methods=["POST"])
@for_teachers
def add_section():
    data = request.get_json()
    section_code = data['sectionCodeValue']
    subject_code = data['subjectCodeValue']
    subject_name = data['subjectNameValue']
    academic_year = data['academicYearValue']
    semester = convert_semester_value(data['semesterValue'])
    learning_outcomes = read_learning_outcomes(data.get('learningOutcomeValues'))
    status = add_section_db(
        section_code=section_code,
        academic_year=academic_year,
        semester=semester,
        subject_code=subject_code,
        subject_name=subject_name,
        learning_outcomes=learning_outcomes,
        user_id=get_current_user_id()
    )
    return jsonify({"message": status[0]}), status[1]

@sec_bp.route("/api/section/duplicate", methods=["POST"])
@for_teachers
def duplicate_section():
    # The class is in the body, because its codes may contain / and other special characters
    data = request.get_json()
    orig_section = get_owned_section(data)
    message, status = duplicate_section_db(
        orig_section=orig_section,
        section_code=read_text(data.get('new_section_code'), "Section", 20),
        academic_year=data.get('new_academic_year'),
        semester=convert_semester_value(data.get('new_semester')),
        subject_code=orig_section.subject_code,
        user_id=get_current_user_id(),
        include_asmts=bool(data.get('include_asmts'))
    )
    return jsonify({"message": message}), status

@sec_bp.route("/api/section/contents", methods=["GET"])
@for_teachers
def section_contents():
    return jsonify(get_contents(get_owned_section(request.args)))

@sec_bp.route("/api/section", methods=["DELETE"])
@for_teachers
def remove_section():
    data = request.get_json()
    delete_section(get_owned_section(data), data.get("typed_section_code"))
    return jsonify({"message": "Class deleted"}), 200

@sec_bp.route("/api/section/deleted", methods=["GET"])
@for_teachers
def deleted_sections():
    return jsonify({"classes": get_deleted_sections(get_current_user_id())})

@sec_bp.route("/api/section/restore", methods=["POST"])
@for_teachers
def restore():
    restore_section(read_section(request.get_json()), get_current_user_id())
    return jsonify({"message": "Class restored"}), 200

@sec_bp.route("/api/section/details", methods=["GET"])
@for_teachers
def section_details():
    section = get_owned_section(request.args)
    return jsonify(get_section(section)), 200

@sec_bp.route("/api/section", methods=["PUT"])
@for_teachers
def edit_section():
    data = request.get_json()
    # Only the original values are in snake_case
    orig_section = get_owned_section(data)
    section_code = data['sectionCodeValue']
    subject_code = data['subjectCodeValue']
    subject_name = data['subjectNameValue']
    academic_year = data['academicYearValue']
    semester = convert_semester_value(data['semesterValue'])
    learning_outcomes = read_learning_outcomes(data.get('learningOutcomeValues'))
    status = edit_section_db(
        orig_section=orig_section,
        section_code=section_code,
        subject_code=subject_code,
        subject_name=subject_name,
        academic_year=academic_year,
        semester=semester,
        learning_outcomes=learning_outcomes,
        user_id=get_current_user_id(),
        saved_outcomes=data.get('savedOutcomes')
    )

    return jsonify({'message' : status[0]}), status[1]

@sec_bp.route("/api/section/learning_outcomes", methods=["DELETE"])
@for_teachers
def remove_learning_outcome():
    data = request.get_json()
    section = get_owned_section(data)
    if type(data.get("code")) is not int:
        raise ApiError("Choose a learning outcome.")
    delete_learning_outcome(section, data["code"], data.get("description"))
    return jsonify({"message": "Learning outcome deleted"}), 200

@sec_bp.route("/api/section/target", methods=["PUT"])
@for_teachers
def change_class_target():
    data = request.get_json()
    set_class_target(get_owned_section(data), data.get("target"))
    return jsonify({"message": "Target saved"}), 200

@sec_bp.route("/api/section/learning_outcomes/target", methods=["PUT"])
@for_teachers
def change_outcome_target():
    data = request.get_json()
    section = get_owned_section(data)
    if "target" not in data:
        raise ApiError("The target is missing from the request.")
    set_outcome_target(section, data.get("code"), data.get("description"), data["target"])
    return jsonify({"message": "Target saved"}), 200

@sec_bp.route("/api/section/grading_scale/preview", methods=["POST"])
@for_teachers
def preview_grading_scale():
    data = request.get_json()
    return jsonify(preview_scale(get_owned_section(data), data.get("minimums")))

@sec_bp.route("/api/section/grading_scale", methods=["PUT"])
@for_teachers
def change_grading_scale():
    data = request.get_json()
    return jsonify({"changed": save_scale(get_owned_section(data), data.get("minimums"), data.get("token"))})

@sec_bp.route("/api/section/program_outcomes", methods=["GET"])
@for_teachers
def program_outcomes():
    return jsonify(get_class_outcomes(get_owned_section(request.args)))

@sec_bp.route("/api/section/program_outcomes/link", methods=["PUT"])
@for_teachers
def link_program_outcome():
    data = request.get_json()
    section = get_owned_section(data)
    set_link(section, data.get("code"), data.get("description"), data.get("program_outcome_id"), data.get("is_linked"))
    return jsonify({"message": "Link saved"}), 200
