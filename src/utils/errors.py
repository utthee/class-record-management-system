from flask import jsonify
from psycopg2.errors import StringDataRightTruncation
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    """An error with a message that is safe to show to the user."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def _error_response(message: str, status: int):
    # Some pages read "error" and others read "message", so send both.
    return jsonify({"success": False, "error": message, "message": message}), status


def register_error_handlers(server):
    @server.errorhandler(ApiError)
    def handle_api_error(e):
        return _error_response(e.message, e.status)

    @server.errorhandler(StringDataRightTruncation)
    def handle_value_too_long(e):
        return _error_response("One of the values is too long.", 400)

    @server.errorhandler(Exception)
    def handle_unexpected_error(e):
        if isinstance(e, HTTPException):
            return e
        # Keep the details in the server log and out of the response.
        server.logger.exception("Unhandled error")
        return _error_response("Internal server error", 500)
