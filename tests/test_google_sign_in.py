"""
Signs in with real signed tokens, through the same code and packages as a real sign-in. Only
Google itself is replaced: a small server on this computer gives out the certificate of a
key that is made up for the test.
"""
import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest
import rsa
from google.auth import crypt, jwt
from google.oauth2 import id_token
from pyasn1.codec.der import encoder
from pyasn1.type import univ, useful
from pyasn1_modules import rfc2459

from src.auth import model
from tests.conftest import TEACHER, one

CLIENT_ID = "test-client-id"


def make_key():
    # Short, so the tests are fast. Google's own keys are longer
    return rsa.newkeys(1024)


def make_certificate(public_key) -> str:
    """A certificate like the ones that Google publishes. Only the key in it matters."""
    algorithm = rfc2459.AlgorithmIdentifier()
    algorithm["algorithm"] = univ.ObjectIdentifier("1.2.840.113549.1.1.11")
    key_algorithm = rfc2459.AlgorithmIdentifier()
    key_algorithm["algorithm"] = univ.ObjectIdentifier("1.2.840.113549.1.1.1")

    certificate = rfc2459.Certificate()
    details = certificate["tbsCertificate"]
    details["version"] = "v3"
    details["serialNumber"] = 1
    details["signature"] = algorithm
    for name in ("issuer", "subject"):
        details[name][0] = rfc2459.RDNSequence()
    for name in ("notBefore", "notAfter"):
        details["validity"][name]["utcTime"] = useful.UTCTime("260101000000Z")
    details["subjectPublicKeyInfo"]["algorithm"] = key_algorithm
    details["subjectPublicKeyInfo"]["subjectPublicKey"] = univ.BitString(hexValue=public_key.save_pkcs1("DER").hex())
    certificate["signatureAlgorithm"] = algorithm
    certificate["signatureValue"] = univ.BitString(hexValue="00")
    return rsa.pem.save_pem(encoder.encode(certificate), "CERTIFICATE").decode()


@pytest.fixture(scope="module")
def keys():
    """The key of "Google", and one of someone else."""
    return make_key(), make_key()


@pytest.fixture(scope="module")
def certificate_address(keys):
    answer = json.dumps({"key-1": make_certificate(keys[0][0])}).encode()

    class Google(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Google)
    Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/certs"
    server.shutdown()
    server.server_close()


@pytest.fixture(autouse=True)
def google(certificate_address, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setattr(id_token, "_GOOGLE_OAUTH2_CERTS_URL", certificate_address)
    assert model.CLIENT_ID == CLIENT_ID


@pytest.fixture
def make_token(keys):
    def make_token(signed_by=0, **changes):
        now = int(time.time())
        details = {
            "iss": "https://accounts.google.com", "aud": CLIENT_ID, "email": "teacher@g.msuiit.edu.ph", "email_verified": True,
            "name": "Tess Teacher", "iat": now, "exp": now + 3600, **changes,
        }
        private_key = keys[signed_by][1].save_pkcs1().decode()
        signer = crypt.RSASigner.from_string(private_key, key_id="key-1")
        return jwt.encode(signer, {name: value for name, value in details.items() if value is not None}).decode()
    return make_token


def sign_in(client, token):
    return client.post("/api/auth/google", json={"token": token})


def is_signed_in(client):
    return client.get("/api/auth/verify").status_code == 200


def test_a_real_token_signs_in_and_signing_out_ends_it(anonymous, make_token):
    response = sign_in(anonymous, make_token())
    assert (response.status_code, response.json["user"]["id"]) == (200, TEACHER)
    cookie = anonymous.get_cookie("auth_token")
    assert cookie.http_only and is_signed_in(anonymous)
    assert anonymous.post("/api/auth/signout").status_code == 200
    anonymous.set_cookie("auth_token", cookie.value)  # a copy of the old login
    assert not is_signed_in(anonymous)


def seconds_from_now(**moments):
    now = int(time.time())
    return {name: now + seconds for name, seconds in moments.items()}


@pytest.mark.parametrize("clock", [{"iat": 7}, {"iat": -3600, "exp": -5}], ids=["7 seconds slow", "5 seconds fast"])
def test_the_clock_of_the_computer_may_be_a_little_off(anonymous, make_token, clock):
    assert sign_in(anonymous, make_token(**seconds_from_now(**clock))).status_code == 200


def refused(client, token):
    response = sign_in(client, token)
    return response.status_code in (400, 403, 500) and client.get_cookie("auth_token") is None and one("SELECT count(*) FROM login_sessions") == (0,)


@pytest.mark.parametrize("moments", [
    {"iat": -7200, "exp": -3600}, {"iat": -3600, "exp": -13}, {"iat": 15}, {"iat": 3600, "exp": 7200},
], ids=["an hour ago", "13 seconds ago", "too early", "an hour too early"])
def test_expired_and_early_tokens_are_refused(anonymous, make_token, moments):
    assert refused(anonymous, make_token(**seconds_from_now(**moments)))


@pytest.mark.parametrize("changes", [
    {"aud": "another-app"}, {"aud": None}, {"iss": "https://accounts.example.com"}, {"iat": None}, {"exp": None},
    {"email_verified": False}, {"email_verified": None}, {"email": "teacher@gmail.com"}, {"email": "teacher@g.msuiit.edu.ph.example.com"}, {"email": None},
])
def test_tokens_for_other_apps_and_accounts_are_refused(anonymous, make_token, changes):
    assert refused(anonymous, make_token(**changes))


def test_tokens_signed_by_someone_else_are_refused(anonymous, make_token):
    assert refused(anonymous, make_token(signed_by=1))


def test_changed_tokens_are_refused(anonymous, make_token):
    header, details, signature = make_token().split(".")
    other = make_token(email="admin@g.msuiit.edu.ph").split(".")[1]
    no_algorithm = jwt._helpers.unpadded_urlsafe_b64encode(b'{"alg": "none", "typ": "JWT"}').decode()
    for token in (
        f"{header}.{other}.{signature}", f"{header}.{details}.", f"{header}.{details}", f"{no_algorithm}.{details}.",
        f"{header}.{details}.{'A' * len(signature)}", f"{header}.{details}.{signature[:-8]}", "x", "x.y.z",
    ):
        assert refused(anonymous, token), token


def test_nobody_signs_in_when_google_does_not_answer(anonymous, make_token, monkeypatch):
    monkeypatch.setattr(id_token, "_GOOGLE_OAUTH2_CERTS_URL", "http://127.0.0.1:9/certs")
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    assert refused(anonymous, make_token())
