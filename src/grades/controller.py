from io import BytesIO

from flask import g, jsonify, request, send_file

from config import EMAIL_TEST_MODE
from src import email_service
from . import grades_bp
from . import model
from .class_export import export_class
from .grading_scale import preview_scale, save_scale
from ..students.model import get_taught_emails
from ..utils.access import for_teachers, get_current_user_id
from ..utils.email_service import EmailError
from ..utils.errors import ApiError


@grades_bp.route("/api/classes/<int:class_id>/grades", methods=["GET"])
@for_teachers
def class_grades(class_id):
    return jsonify(model.get_class_grades(class_id, get_current_user_id()))


@grades_bp.route("/api/classes/<int:class_id>/scores", methods=["PUT"])
@for_teachers
def save_score(class_id):
    return jsonify({"message": "Data successfully saved!", **model.save_score(class_id, request.get_json())})


@grades_bp.route("/api/classes/<int:class_id>/scores/review", methods=["POST"])
@for_teachers
def review_old_zeros(class_id):
    data = request.get_json()
    return jsonify({"reviewed": model.review_zeros(class_id, data.get("answer"), data.get("items"))})


@grades_bp.route("/api/classes/<int:class_id>/outcome_results", methods=["GET"])
@for_teachers
def outcome_results(class_id):
    return jsonify(model.get_outcome_results(class_id))


@grades_bp.route("/api/classes/<int:class_id>/export", methods=["GET"])
@for_teachers
def export(class_id):
    name, content = export_class(class_id)
    response = send_file(BytesIO(content), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name=name)
    response.headers["Cache-Control"] = "no-store"
    return response


# ---- The grading scale of a class

@grades_bp.route("/api/classes/<int:class_id>/grading_scale/preview", methods=["POST"])
@for_teachers
def preview_grading_scale(class_id):
    return jsonify(preview_scale(class_id, request.get_json().get("minimums")))


@grades_bp.route("/api/classes/<int:class_id>/grading_scale", methods=["PUT"])
@for_teachers
def change_grading_scale(class_id):
    data = request.get_json()
    return jsonify({"changed": save_scale(class_id, data.get("minimums"), data.get("token"))})


# ---- Emails. Only to students in a class of this teacher

def _check_recipients(recipients):
    allowed = get_taught_emails(get_current_user_id())
    for address in recipients:
        if not isinstance(address, str) or address.lower() not in allowed:
            raise ApiError(f"{address} is not a student in your classes.", 403)

def _sent_message(message):
    if EMAIL_TEST_MODE:
        return "Test mode is on: sent to the test inbox, not to students."
    return message

@grades_bp.route("/api/emails", methods=["POST"])
@for_teachers
def email_grades():
    data = request.get_json()
    to_email = data.get("to")
    subject = data.get("subject")
    html_content = data.get("html_content")
    text_content = data.get("text_content")

    if not subject or (not html_content and not text_content):
        raise ApiError("Missing subject or email content")
    _check_recipients([to_email])

    try:
        email_service.send_email(
            to=to_email,
            subject=subject,
            html_content=html_content,
            text_content=text_content,
            reply_to=g.user["email"]
        )
    except EmailError as e:
        raise ApiError(str(e), 502)
    return jsonify({"message": _sent_message(f"Email successfully sent to {to_email}")}), 200

@grades_bp.route("/api/emails/batch", methods=["POST"])
@for_teachers
def email_grades_to_many():
    emails = request.get_json().get("emails")
    if not isinstance(emails, list) or not emails:
        raise ApiError("'emails' must be a non-empty list")
    if any(not email.get("html") for email in emails):
        raise ApiError("Each email must have html content")
    _check_recipients(email.get("to") for email in emails)

    try:
        email_service.send_emails_batch([
            {
                "to": email["to"],
                "subject": email.get("subject", ""),
                "html": email["html"],
                "text": email.get("text")
            }
            for email in emails
        ], reply_to=g.user["email"])
    except EmailError as e:
        raise ApiError(str(e), 502)
    return jsonify({"message": _sent_message("Batch emails sent successfully!")}), 200
