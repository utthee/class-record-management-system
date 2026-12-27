from flask import jsonify
from psycopg2.errors import CheckViolation, StringDataRightTruncation
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    """An error with a message that is safe to show to the user."""

    def __init__(self, message: str, status: int = 400, code: str | None = None, data: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code  # tells the browser what happened, without reading the message
        self.data = data or {}  # more details for the browser


def _error_response(message: str, status: int, code: str | None = None, data: dict | None = None):
    # Some pages read "error" and others read "message", so send both.
    return jsonify({"success": False, "error": message, "message": message, **({"code": code} if code else {}), **(data or {})}), status


def register_error_handlers(server):
    @server.errorhandler(ApiError)
    def handle_api_error(e):
        return _error_response(e.message, e.status, e.code, e.data)

    @server.errorhandler(StringDataRightTruncation)
    def handle_value_too_long(e):
        return _error_response("One of the values is too long.", 400)

    @server.errorhandler(CheckViolation)
    def handle_broken_rule(e):
        # The checks of the app have better messages. This is for what only the database noticed
        return _error_response("One of the values is empty or not possible.", 400)

    @server.errorhandler(Exception)
    def handle_unexpected_error(e):
        if isinstance(e, HTTPException):
            return e
        # Keep the details in the server log and out of the response.
        server.logger.exception("Unhandled error")
        return _error_response("Internal server error", 500)
