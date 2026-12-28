import pytest

from src.grades import controller
from src.utils import email_service
from tests.conftest import TEACHER, one


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(email_service.resend.Emails, "send", sent.append)
    monkeypatch.setattr(email_service.resend.Batch, "send", sent.extend)
    return sent


def set_test_mode(monkeypatch, value):
    monkeypatch.setattr(controller, "EMAIL_TEST_MODE", value)
    monkeypatch.setattr(email_service, "EMAIL_TEST_MODE", value)


def send(client, to):
    single = client.post("/api/emails", json={"to": to, "subject": "Grades", "html_content": "Hi"})
    batch = client.post("/api/emails/batch", json={"emails": [{"to": to, "subject": "Grades", "html": "Hi"}]})
    return single, batch


def test_test_mode_never_emails_students(teacher, outbox, monkeypatch):
    set_test_mode(monkeypatch, True)
    for response in send(teacher, "ana@example.com"):
        assert response.status_code == 200
        assert "Test mode is on" in response.json["message"]
    assert [email["to"] for email in outbox] == [["delivered@resend.dev"], ["delivered+0@resend.dev"]]


def test_real_mode_emails_the_student(teacher, outbox, monkeypatch):
    set_test_mode(monkeypatch, False)
    for response in send(teacher, "ana@example.com"):
        assert response.status_code == 200
        assert "Test mode" not in response.json["message"]
    assert [email["to"] for email in outbox] == [["ana@example.com"], ["ana@example.com"]]


@pytest.mark.parametrize("to", ["ben@example.com", "stranger@example.com", ["ana@example.com"], None])
def test_only_email_your_own_students(teacher, outbox, to):
    for response in send(teacher, to):
        assert response.status_code == 403
    assert outbox == []


def test_failed_emails_are_reported(teacher, monkeypatch):
    def fail(*args):
        raise RuntimeError("no connection")

    monkeypatch.setattr(email_service.resend.Emails, "send", fail)
    monkeypatch.setattr(email_service.resend.Batch, "send", fail)
    for response in send(teacher, "ana@example.com"):
        assert response.status_code == 502


def test_replies_go_to_the_teacher_who_sends_it(teacher, outbox):
    """The address of the app is not read by anybody. The browser can't choose another one."""
    teacher.post("/api/emails", json={"to": "ana@example.com", "subject": "Grades", "html_content": "Hi", "reply_to": "other@example.com"})
    teacher.post("/api/emails/batch", json={"emails": [{"to": "ana@example.com", "subject": "Grades", "html": "Hi", "reply_to": "other@example.com"}] * 2})
    [address] = one("SELECT email FROM users WHERE id = %s", (TEACHER,))
    assert [email["reply_to"] for email in outbox] == [address] * 3
