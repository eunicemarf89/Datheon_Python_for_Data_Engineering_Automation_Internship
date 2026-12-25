"""Send the summary report: always to a file, and by email if set up."""
import logging
import os
import smtplib
from email.message import EmailMessage

log = logging.getLogger(__name__)

EMAIL_SETTINGS = ["SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "ALERT_TO"]


def send(subject, body, folder):
    """Return True if an email went out. A broken email never stops the pipeline."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "latest_alert.txt").write_text(f"{subject}\n\n{body}\n", encoding="utf-8")
    log.info("%s\n%s", subject, body)

    if not all(os.getenv(name) for name in EMAIL_SETTINGS):
        log.info("Email not configured; the report was saved to a file")
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = os.environ["SMTP_USER"]
    message["To"] = os.environ["ALERT_TO"]
    message.set_content(body)
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
        with smtplib.SMTP(os.environ["SMTP_HOST"], port, timeout=20) as server:
            server.starttls()
            server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            server.send_message(message)
        return True
    except (OSError, ValueError, smtplib.SMTPException) as error:
        log.error("Email failed: %s", error)
        return False
