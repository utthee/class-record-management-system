from flask import jsonify, request
from . import asmt_bp
from .model import *

from src.utils.access import get_owned_section
from src.utils.errors import ApiError

def _read_assessment(data) -> dict:
    """Read and clean the assessment fields shared by the add and edit forms."""
    required = ('title', 'date_held', 'description', 'max_score', 'benchmark', 'type', 'weight')
    if any(data.get(field) in (None, '') for field in required):
        raise ApiError('Missing required fields')

    try:
        benchmark = float(data['benchmark'])
        weight = float(data['weight'])
    except (TypeError, ValueError):
        raise ApiError('Benchmark and weight must be numbers')

    return {
        'title': data['title'].title().strip(),
        'date_held': data['date_held'],
        'description': data['description'].capitalize().strip(),
        'max_score': data['max_score'],
        'benchmark': benchmark,
        'type_val': data['type'].title().strip(),
        'weight': weight,
        'learning_outcome_codes': data.get('selectedOutcomes', [])
    }

@asmt_bp.route("/api/section/assessments", methods=['GET'])
def assessment():
    section = get_owned_section(request.args)
    result = get_assessments(section)

    for assessment in result['assessments']:
        if assessment.get('date_taken'):
            assessment['date_taken'] = assessment['date_taken'].isoformat()

    return jsonify(result), 200

@asmt_bp.route("/api/section/assessments/add", methods=['POST'])
def add_assessment():
    data = request.get_json()
    section = get_owned_section(data)
    add_assessment_db(section, **_read_assessment(data))
    return jsonify({'message': 'Assessment added successfully'}), 200

@asmt_bp.route("/api/section/assessments/edit", methods=['PUT'])
def edit_assessment():
    data = request.get_json()
    section = get_owned_section(data)
    # Use the saved title as it is, so older titles that are not in title case still match
    edit_assessment_db(section, data.get('old_title'), **_read_assessment(data))
    return jsonify({'message': 'Assessment updated successfully'}), 200

@asmt_bp.route("/api/section/assessments/delete", methods=['DELETE'])
def delete_assessment():
    data = request.get_json()
    section = get_owned_section(data)
    delete_assessment_db(section, data.get('title'))
    return jsonify({'message': 'Assessment deleted successfully'}), 200
