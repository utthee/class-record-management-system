from flask import jsonify, request
from . import asmt_bp
from .model import *

from src.utils.access import for_teachers, get_owned_section
from src.utils.errors import ApiError
from src.utils.validation import read_date, read_max_score, read_share, read_text

def _read_assessment(data) -> dict:
    """Read and check the assessment fields shared by the add and edit forms."""
    outcomes = data.get('selectedOutcomes', [])
    if not isinstance(outcomes, list) or not all(type(code) is int for code in outcomes):
        raise ApiError('Choose a learning outcome from the list.')

    return {
        'title': read_text(data.get('title'), 'Title', 100).title(),
        'date_held': read_date(data.get('date_held')),
        'description': read_text(data.get('description'), 'Description', 128).capitalize(),
        'max_score': read_max_score(data.get('max_score')),
        'benchmark': read_share(data.get('benchmark'), 'Benchmark'),
        'type_val': read_text(data.get('type'), 'Type', 50).title(),
        'weight': read_share(data.get('weight'), 'Weight'),
        'learning_outcome_codes': outcomes
    }

@asmt_bp.route("/api/section/assessments", methods=['GET'])
@for_teachers
def assessment():
    section = get_owned_section(request.args)
    result = get_assessments(section)

    for assessment in result['assessments']:
        if assessment.get('date_taken'):
            assessment['date_taken'] = assessment['date_taken'].isoformat()

    return jsonify(result), 200

@asmt_bp.route("/api/section/assessments/add", methods=['POST'])
@for_teachers
def add_assessment():
    data = request.get_json()
    section = get_owned_section(data)
    add_assessment_db(section, **_read_assessment(data))
    return jsonify({'message': 'Assessment added successfully'}), 200

@asmt_bp.route("/api/section/assessments/edit", methods=['PUT'])
@for_teachers
def edit_assessment():
    data = request.get_json()
    section = get_owned_section(data)
    # Use the saved title as it is, so older titles that are not in title case still match
    edit_assessment_db(section, data.get('old_title'), **_read_assessment(data))
    return jsonify({'message': 'Assessment updated successfully'}), 200

@asmt_bp.route("/api/section/assessments/delete", methods=['DELETE'])
@for_teachers
def delete_assessment():
    data = request.get_json()
    section = get_owned_section(data)
    delete_assessment_db(section, data.get('title'))
    return jsonify({'message': 'Assessment deleted successfully'}), 200
