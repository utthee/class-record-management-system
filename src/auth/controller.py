from flask import request, jsonify, make_response
from . import auth_bp
from ..auth.model import (
    verify_google_token,
    sign_in_user,
)
from config import CLIENT_ID, SCHOOL_EMAIL_DOMAIN
from ..utils.access import check_status, for_everyone
from ..utils.errors import ApiError
from ..utils.sessions import end_session, read_session, start_session

@auth_bp.route("/api/auth/client_id", methods=["GET"])
@for_everyone
def google_client_id():
    # The client ID is public. The login page needs it to show the Google button.
    return jsonify({"client_id": CLIENT_ID})


@auth_bp.route("/api/auth/google", methods=["POST"])
@for_everyone
def google_auth():
    try:
        data = request.get_json()
        token = data.get("token")

        if not token:
            return jsonify({"error": "Missing Google token"}), 400

        idinfo = verify_google_token(token)
        email = idinfo.get("email")
        name = idinfo.get("name", "")
        picture = idinfo.get("picture", "")

        if not email or not idinfo.get("email_verified") or not email.lower().endswith(f"@{SCHOOL_EMAIL_DOMAIN}"):
            return jsonify({"error": "Only MSU-IIT accounts are allowed"}), 403

        user = sign_in_user(email, name, picture)
        # Someone who is waiting may sign in, but only sees that they are waiting
        if user["status"] != "waiting":
            check_status(user["status"])

        resp = make_response(jsonify({"message": "Login successful", "user": user}))
        token = start_session(user["id"])

        resp.set_cookie(
            "auth_token",
            token,
            httponly=True,
            samesite="Lax",
            secure=False  
        )
        return resp

    except ApiError:
        raise
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        print("Error during login:", e)
        return jsonify({"error": "Login failed"}), 500


@auth_bp.route("/api/auth/verify", methods=["GET"])
@for_everyone
def verify_auth():
    user = read_session(request.cookies.get("auth_token"))
    if user is None:
        raise ApiError("Please log in to continue.", 401)
    if user["status"] != "waiting":
        check_status(user["status"])
    return jsonify({"authenticated": True, "user": user}), 200

@auth_bp.route("/api/auth/signout", methods=["POST"])
@for_everyone
def signout():
    end_session(request.cookies.get("auth_token"))
    resp = make_response(jsonify({"message": "Signed out successfully"}))
    resp.set_cookie("auth_token", "", expires=0)  # delete cookie
    return resp
