from flask import request, jsonify
from . import cls_rcd_bp
from .model import *

from config import EMAIL_TEST_MODE
from src import email_service
from src.student.model import get_taught_emails
from src.utils.access import for_teachers, get_owned_section
from src.utils.email_service import EmailError
from src.utils.errors import ApiError
from src.utils.general import get_current_user_id

@cls_rcd_bp.route("/api/class_record", methods=["GET"])
@for_teachers
def api_class_record():
    section = get_owned_section(request.args)
    return jsonify(get_class_record(*section, user_id=get_current_user_id()))

@cls_rcd_bp.route("/api/v2/class_record", methods=["PUT"])
@for_teachers
def save_class_record():
    data = request.get_json()
    section = get_owned_section(data)
    saved = update_class_record(
        *section,
        asmt_title=data.get("asmtId"),
        data=data,
        student_id=data.get("student_id")
    )
    return jsonify({"message": "Data successfully saved!", **saved}), 200

@cls_rcd_bp.route("/api/class_record/review_zeros", methods=["POST"])
@for_teachers
def review_old_zeros():
    data = request.get_json()
    section = get_owned_section(data)
    reviewed = review_zeros(*section, answer=data.get("answer"), items=data.get("items"))
    return jsonify({"reviewed": reviewed}), 200

def _check_recipients(recipients):
    allowed = get_taught_emails(get_current_user_id())
    for address in recipients:
        if not isinstance(address, str) or address.lower() not in allowed:
            raise ApiError(f"{address} is not a student in your sections.", 403)

def _sent_message(message):
    if EMAIL_TEST_MODE:
        return "Test mode is on: sent to the test inbox, not to students."
    return message

@cls_rcd_bp.route("/api/class_record/send_email", methods=["POST"])
@for_teachers
def send_class_record_email():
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
            text_content=text_content
        )
    except EmailError as e:
        raise ApiError(str(e), 502)
    return jsonify({"message": _sent_message(f"Email successfully sent to {to_email}")}), 200

@cls_rcd_bp.route("/api/class_record/send_email_batch", methods=["POST"])
@for_teachers
def send_class_record_email_batch():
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
        ])
    except EmailError as e:
        raise ApiError(str(e), 502)
    return jsonify({"message": _sent_message("Batch emails sent successfully!")}), 200

@cls_rcd_bp.route("/api/clo", methods=["GET"])
@for_teachers
def api_clo():
    section = get_owned_section(request.args)
    return jsonify(get_clo(*section))

@cls_rcd_bp.route("/api/achievements", methods=["GET"])
@for_teachers
def api_achievement():
    section = get_owned_section(request.args)
    return jsonify({"success": True, "data": get_data_for_achievement(*section)})
