from datetime import timedelta

import jwt
import pytest

import config
from src.utils import sessions
from tests.conftest import TEACHER, one


def token_of(client):
    return client.get_cookie("auth_token").value


def statuses(client, token):
    client.set_cookie("auth_token", token)
    return client.get("/api/section").status_code, client.get("/api/auth/verify").status_code


def test_signing_out_ends_the_session_on_the_server(teacher):
    copied = token_of(teacher)
    assert statuses(teacher, copied) == (200, 200)
    assert teacher.post("/api/auth/signout").status_code == 200
    assert teacher.get_cookie("auth_token") is None
    assert statuses(teacher, copied) == (401, 401)


def test_other_devices_stay_signed_in(app, teacher):
    other_device = app.test_client()
    token = sessions.start_session(TEACHER, "teacher@g.msuiit.edu.ph")
    teacher.post("/api/auth/signout")
    assert statuses(other_device, token) == (200, 200)


def test_expired_logins_are_rejected_and_cleaned_up(anonymous, monkeypatch):
    monkeypatch.setattr(sessions, "SESSION_LENGTH", timedelta(seconds=-1))
    assert statuses(anonymous, sessions.start_session(TEACHER, "teacher@g.msuiit.edu.ph")) == (401, 401)
    monkeypatch.undo()
    sessions.start_session(TEACHER, "teacher@g.msuiit.edu.ph")
    assert one("SELECT count(*) FROM login_session") == (1,)


@pytest.mark.parametrize("change", [{"session_id": None}, {"session_id": "0" * 32}, {"user_id": 2}])
def test_token_must_match_a_stored_login(anonymous, change):
    token = sessions.start_session(TEACHER, "teacher@g.msuiit.edu.ph")
    payload = jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"]) | change
    changed = jwt.encode({k: v for k, v in payload.items() if v is not None}, config.SECRET_KEY, algorithm="HS256")
    assert statuses(anonymous, changed) == (401, 401)


def test_signing_out_twice_is_fine(teacher, anonymous):
    assert anonymous.post("/api/auth/signout").status_code == 200
    anonymous.set_cookie("auth_token", "not a token")
    assert anonymous.post("/api/auth/signout").status_code == 200
