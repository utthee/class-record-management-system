from flask import Response, jsonify

from . import school_logo_bp
from .logo import ALT_TEXT, find_logo
from ..utils.access import for_everyone
from ..utils.errors import ApiError


# Both are open to everyone, because the sign-in page shows the logo too

@school_logo_bp.route("/api/school-logo", methods=["GET"])
@for_everyone
def about_logo():
    """Where the picture is and its size, or null if there is none to show."""
    logo = find_logo()
    return jsonify({"logo": logo and {"url": f"/api/school-logo/{logo.version}.png", "width": logo.width, "height": logo.height, "alt": ALT_TEXT}})


@school_logo_bp.route("/api/school-logo/<version>.png", methods=["GET"])
@for_everyone
def logo_picture(version):
    logo = find_logo()
    if logo is None or version != logo.version:
        raise ApiError("There is no logo here.", 404)
    return Response(logo.content, mimetype="image/png", headers={"Cache-Control": "public, max-age=86400"})
