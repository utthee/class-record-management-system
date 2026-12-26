from flask import request, jsonify
from . import cls_rcd_bp
from .model import *

from src import email_service
from src.utils.access import get_owned_section

@cls_rcd_bp.route("/api/class_record", methods=["GET"])
def api_class_record():
    section = get_owned_section(request.args)
    return jsonify(get_class_record(*section))

@cls_rcd_bp.route("/api/v2/class_record", methods=["PUT"])
def save_class_record():
    data = request.get_json()
    section = get_owned_section(data)
    update_class_record(
        *section,
        asmt_title=data.get("asmtId"),
        asmt_score=data.get("asmtScore"),
        percentage=data.get("percentage"),
        student_id=data.get("student_id")
    )
    return jsonify({"message":"Data successfully saved!"}), 200

@cls_rcd_bp.route("/api/class_record/send_email", methods=["POST"])
def send_class_record_email():
    data = request.json

    if not data:
        return jsonify({"message":"No data provided"}), 400

    to_email = data.get("to")
    subject = data.get("subject")
    html_content = data.get("html_content")
    text_content = data.get("text_content")

    if not subject or (not html_content and not text_content):
        return jsonify({"message": "Missing subject or email content"}), 400

    try:
        email_service.send_email(
            to="delivered@resend.dev",
            subject=subject,
            html_content=html_content,
            text_content=text_content
        )
        return jsonify({"message":"Email sent successfully!"}), 200
    except Exception as e:
        return jsonify({"message":"ERROR", "error": str(e)}), 500

@cls_rcd_bp.route("/api/class_record/send_email_batch", methods=["POST"])
def send_class_record_email_batch():
    data = request.json

    if not data:
        return jsonify({"message": "No data provided"}), 400

    emails_data = data.get("emails")
    if not isinstance(emails_data, list) or not emails_data:
        return jsonify({"message": "'emails' must be a non-empty list"}), 400

    if not email_service:
        return jsonify({"message": "Email service not initialized"}), 500

    # Normalize payload for Resend
    normalized_emails = []
    for idx, email in enumerate(emails_data):
        try:
            # Ensure `to` is always a list
            to_email = email.get("to")
            if isinstance(to_email, str):
                to_email = [to_email]
            elif not isinstance(to_email, list):
                return jsonify({
                    "message": f"`to` must be a string or an array (email index {idx})",
                    "email_data": email
                }), 400
            
            # Validate email addresses
            for addr in to_email:
                if not isinstance(addr, str) or '@' not in addr:
                    return jsonify({
                        "message": f"Invalid email address: {addr} (email index {idx})"
                    }), 400

            # Rename html_content to html if necessary
            html_content = email.get("html_content") or email.get("html")
            if not html_content:
                return jsonify({
                    "message": f"Each email must have html content (email index {idx})"
                }), 400

            normalized_emails.append({
                "to": to_email,
                "subject": email.get("subject", ""),
                "html": html_content,
                "text": email.get("text")  # optional
            })
        except Exception as e:
            return jsonify({
                "message": f"Error processing email at index {idx}: {str(e)}"
            }), 400

    try:
        # Make sure we're passing the normalized emails
        resp = email_service.send_emails_batch(emails_data=normalized_emails)
        return jsonify({
            "message": "Batch emails sent successfully!",
            "response": resp
        }), 200
    except Exception as e:
        # Log the actual error for debugging
        print(f"Email service error: {str(e)}")
        return jsonify({"message": "ERROR", "error": str(e)}), 500

@cls_rcd_bp.route("/api/clo", methods=["GET"])
def api_clo():
    section = get_owned_section(request.args)
    return jsonify(get_clo(*section))

@cls_rcd_bp.route("/api/achievements", methods=["GET"])
def api_achievement():
    section = get_owned_section(request.args)
    return jsonify({"success": True, "data": get_data_for_achievement(*section)})
