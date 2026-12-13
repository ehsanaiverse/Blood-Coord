"""Email delivery for verification codes.

Providers (settings.EMAIL_PROVIDER):
- "console" (default): log the message only — development, no real email.
- "smtp": send via SMTP (Gmail app password, Brevo, etc.) using stdlib
  smtplib. Requires SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM.
"""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def mask_email(email: str) -> str:
    """e***@gmail.com — safe to show in API responses."""
    local, _, domain = email.partition("@")
    if not domain:
        return "***"
    return f"{local[:1]}***@{domain}"


def send_email(to: str, subject: str, body: str) -> bool:
    provider = settings.EMAIL_PROVIDER.lower()
    if provider == "console":
        logger.info("[EMAIL:console] To %s | %s | %s", to, subject, body)
        return True
    if provider == "smtp":
        return _send_smtp(to, subject, body)
    raise RuntimeError(f"Unknown EMAIL_PROVIDER: {settings.EMAIL_PROVIDER!r}")


def _send_smtp(to: str, subject: str, body: str) -> bool:
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=30) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        logger.error("SMTP send to %s failed: %s", to, exc)
        raise RuntimeError("Failed to send verification email.") from exc
    logger.info("[EMAIL:smtp] Sent to %s | %s", to, subject)
    return True
