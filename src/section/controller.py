from flask import jsonify, request
from . import sec_bp
from .model import *
from .program_outcomes import get_class_outcomes, set_link
from src.utils.access import for_teachers, get_owned_section
from src.utils.errors import ApiError
from src.utils.general import get_current_user_id, convert_semester_value

@sec_bp.route("/api/section", methods=['GET'])
@for_teachers
def section():
    subject_list = get_all_sections(get_current_user_id())
    return jsonify({"subjects":subject_list})

@sec_bp.route("/api/section/academic_years", methods=['GET'])
@for_teachers
def academic_years():
    academic_yrs = get_academic_years()
    return jsonify({"academic_years":academic_yrs})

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

@sec_bp.route("/api/section/<orig_a_year>/<orig_sem>/<orig_sec_code>/<orig_sub_code>/duplicate", methods=["POST"])
@for_teachers
def duplicate_section(orig_a_year, orig_sem, orig_sec_code, orig_sub_code):
    orig_section = get_owned_section({
        "section_code": orig_sec_code,
        "subject_code": orig_sub_code,
        "academic_year": orig_a_year,
        "semester": orig_sem
    })
    data = request.get_json()
    academic_year = data['academic_year']
    semester = data['semester']
    section_code = data['section_code']
    subject_code = data['subject_code']
    include_asmts = data['include_asmts']

    status = duplicate_section_db(
        orig_section=orig_section,
        section_code=section_code,
        academic_year=academic_year,
        semester=convert_semester_value(semester),
        subject_code=subject_code,
        user_id=get_current_user_id(),
        include_asmts=include_asmts
    )
    return jsonify({"message": f"{status[0]}"}), status[1]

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
