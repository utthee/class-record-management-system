from flask import jsonify

from . import overview_bp
from .model import get_overview
from ..utils.access import for_teachers


@overview_bp.route("/api/classes/<int:class_id>/overview", methods=["GET"])
@for_teachers
def overview(class_id):
    return jsonify(get_overview(class_id))
