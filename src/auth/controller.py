from flask import request, jsonify, make_response
from . import auth_bp
from ..auth.model import (
    verify_google_token,
    get_or_create_user,
)
from config import CLIENT_ID
from ..utils.access import is_teacher
from ..utils.sessions import end_session, read_session, start_session

@auth_bp.route("/api/auth/client_id", methods=["GET"])
def google_client_id():
    # The client ID is public. The login page needs it to show the Google button.
    return jsonify({"client_id": CLIENT_ID})


@auth_bp.route("/api/auth/google", methods=["POST"])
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

        if not email or not email.endswith("@g.msuiit.edu.ph"):
            return jsonify({"error": "Only MSU-IIT accounts are allowed"}), 403
        if not is_teacher(email):
            return jsonify({"error": "This account is not on the approved teacher list."}), 403

        user_id = get_or_create_user(email, name, picture)

        token = start_session(user_id, email)

        resp = make_response(
            jsonify({
                "message": "Login successful",
                "user": {"id": user_id, "email": email, "name": name, "picture": picture},
            })
        )
        resp.set_cookie(
            "auth_token",
            token,
            httponly=True,
            samesite="Lax",
            secure=False  
        )
        return resp

    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        print("Error during login:", e)
        return jsonify({"error": "Login failed"}), 500


@auth_bp.route("/api/auth/verify", methods=["GET"])
def verify_auth():
    user = read_session(request.cookies.get("auth_token"))
    if user is None:
        return jsonify({"authenticated": False, "error": "Please log in to continue."}), 401
    if not is_teacher(user["email"]):
        return jsonify({"authenticated": False, "error": "Not an approved teacher"}), 403
    return jsonify({"authenticated": True, "user": {"user_id": user["user_id"], "email": user["email"]}}), 200

@auth_bp.route("/api/auth/signout", methods=["POST"])
def signout():
    end_session(request.cookies.get("auth_token"))
    resp = make_response(jsonify({"message": "Signed out successfully"}))
    resp.set_cookie("auth_token", "", expires=0)  # delete cookie
    return resp
