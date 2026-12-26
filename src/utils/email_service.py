import logging

import resend

from config import EMAIL_TEST_MODE, RESEND_API_KEY, RESEND_FROM_EMAIL

logger = logging.getLogger(__name__)

BATCH_LIMIT = 50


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

    def send_email(self, to: str, subject: str, html_content: str | None, text_content: str | None):
        if not resend.api_key:
            raise EmailError("Resend API key is not configured.")

        recipients = ["delivered@resend.dev"] if EMAIL_TEST_MODE else [to]
        params = {"from": RESEND_FROM_EMAIL, "to": recipients, "subject": subject}
        if html_content:
            params["html"] = html_content
        if text_content:
            params["text"] = text_content

        try:
            response = resend.Emails.send(params)
            logger.info(f"Email sent to {recipients}: {response}")
        except Exception as e:
            logger.error(f"Failed to send email to {recipients}: {e}")
            raise EmailError(f"Failed to send email: {str(e)}")

    def send_emails_batch(self, emails: list[dict]):
        """Every email has "to", "subject", "html" and "text"."""
        if len(emails) > BATCH_LIMIT:
            raise EmailError(f"Batch exceeds limit of {BATCH_LIMIT} emails.")

        prepared = [
            {
                "from": RESEND_FROM_EMAIL,
                "to": [f"delivered+{i}@resend.dev"] if EMAIL_TEST_MODE else [email["to"]],
                "subject": email["subject"],
                "html": email["html"],
                "text": email["text"],
            }
            for i, email in enumerate(emails)
        ]
        try:
            resend.Batch.send(prepared)
        except Exception as e:
            logger.error(f"Batch send failed: {e}")
            raise EmailError(f"Failed to send emails: {e}")
