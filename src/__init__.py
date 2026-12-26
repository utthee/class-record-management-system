from flask import Flask
from .utils.email_service import EmailService
from .utils.errors import register_error_handlers

email_service = EmailService()

def start_server() -> Flask:
    server = Flask(__name__, static_folder="client/dist", static_url_path="/")
    email_service.init_app(server)
    register_error_handlers(server)

    from .utils.access import require_json_object, require_login
    server.before_request(require_login)
    server.before_request(require_json_object)

    from .assessment import asmt_bp
    from .section import sec_bp
    from .student import std_bp
    from .auth import auth_bp
    from .class_record import cls_rcd_bp

    server.register_blueprint(asmt_bp)
    server.register_blueprint(sec_bp)
    server.register_blueprint(std_bp)
    server.register_blueprint(auth_bp)
    server.register_blueprint(cls_rcd_bp)

    from .class_record.commands import recalculate_grades
    from .class_record.report import grade_report
    from .student.commands import correct_student
    server.cli.add_command(correct_student)
    server.cli.add_command(recalculate_grades)
    server.cli.add_command(grade_report)

    return server
