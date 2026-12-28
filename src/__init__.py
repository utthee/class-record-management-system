from flask import Flask
from .utils.email_service import EmailService
from .utils.errors import register_error_handlers
from .utils.json_numbers import NumberJSONProvider

email_service = EmailService()

def start_server() -> Flask:
    server = Flask(__name__, static_folder="client/dist", static_url_path="/")
    server.json = NumberJSONProvider(server)
    email_service.warn_without_key()
    register_error_handlers(server)

    from .utils.access import check_access, require_json_object
    server.before_request(check_access)
    server.before_request(require_json_object)

    from .assessments.controller import assessments_bp
    from .classes.controller import classes_bp
    from .outcomes.controller import outcomes_bp
    from .students.controller import students_bp
    from .auth.controller import auth_bp
    from .grades.controller import grades_bp
    from .admin.controller import admin_bp
    from .attendance.controller import attendance_bp
    from .overview.controller import overview_bp
    from .school_logo.controller import school_logo_bp

    server.register_blueprint(assessments_bp)
    server.register_blueprint(classes_bp)
    server.register_blueprint(outcomes_bp)
    server.register_blueprint(students_bp)
    server.register_blueprint(auth_bp)
    server.register_blueprint(grades_bp)
    server.register_blueprint(admin_bp)
    server.register_blueprint(attendance_bp)
    server.register_blueprint(overview_bp)
    server.register_blueprint(school_logo_bp)

    from .admin.commands import import_teachers, make_admin
    from .admin.accounts import warn_without_admin
    from .grades.grade_report import check_scores, grade_report
    from .students.commands import correct_student
    for command in (import_teachers, make_admin, correct_student, grade_report, check_scores):
        server.cli.add_command(command)

    with server.app_context():
        warn_without_admin()

    return server
