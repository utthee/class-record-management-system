import logging
import time

import resend

from config import EMAIL_TEST_MODE, RESEND_API_KEY, RESEND_FROM_EMAIL
from ..school_logo.logo import add_to_email, find_logo

logger = logging.getLogger(__name__)

BATCH_LIMIT = 50
WAITS = (1, 2, 4)  # seconds, if Resend says that the emails come too fast. It did not send that one


class EmailError(Exception):
    pass


class EmailService:
    """Sends emails with Resend. In test mode they go to Resend's test inbox instead."""

    def __init__(self):
        resend.api_key = RESEND_API_KEY

    def warn_without_key(self):
        """Runs when the app starts."""
        if not resend.api_key:
            logger.warning("RESEND_API_KEY not configured.")

    def send_email(self, to: str, subject: str, html_content: str | None, text_content: str | None, reply_to: str | None = None):
        if not resend.api_key:
            raise EmailError("Resend API key is not configured.")

        recipients = ["delivered@resend.dev"] if EMAIL_TEST_MODE else [to]
        params = {"from": RESEND_FROM_EMAIL, "to": recipients, "subject": subject, **_replies(reply_to)}
        if html_content:
            params["html"], attachments = add_to_email(html_content, find_logo())
            if attachments:
                params["attachments"] = attachments
        if text_content:
            params["text"] = text_content

        try:
            response = _send_one(params)
            logger.info(f"Email sent to {recipients}: {response}")
        except Exception as e:
            logger.error(f"Failed to send email to {recipients}: {e}")
            raise EmailError(f"Failed to send email: {str(e)}")

    def send_emails_batch(self, emails: list[dict], reply_to: str | None = None):
        """
        Every email has "to", "subject", "html" and "text". Resend takes no pictures in a batch, so only an email on its
        own has the logo of the school. EmailDialog.jsx sends them one by one if there is a logo.
        """
        if len(emails) > BATCH_LIMIT:
            raise EmailError(f"Batch exceeds limit of {BATCH_LIMIT} emails.")

        logo = find_logo() if len(emails) == 1 else None
        contents = [add_to_email(email["html"], logo) for email in emails]
        prepared = [
            {
                "from": RESEND_FROM_EMAIL,
                "to": [f"delivered+{i}@resend.dev"] if EMAIL_TEST_MODE else [email["to"]],
                "subject": email["subject"],
                **_replies(reply_to),
                "html": html,
                "text": email["text"],
                **({"attachments": attachments} if attachments else {}),
            }
            for i, (email, (html, attachments)) in enumerate(zip(emails, contents, strict=True))
        ]
        try:
            if contents[0][1]:
                _send_one(prepared[0])
            else:
                resend.Batch.send(prepared)
        except Exception as e:
            logger.error(f"Batch send failed: {e}")
            raise EmailError(f"Failed to send emails: {e}")


def _replies(address: str | None) -> dict:
    """Replies go to the teacher, because nobody reads the address that the app sends from."""
    return {"reply_to": address} if address else {}


def _send_one(params: dict):
    for wait in (*WAITS, None):
        try:
            return resend.Emails.send(params)
        except resend.exceptions.ResendError as error:
            if str(error.code) != "429" or wait is None:
                raise
            time.sleep(wait)
