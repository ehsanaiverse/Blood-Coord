"""SMS delivery for verification codes.

Provider is selected with the SMS_PROVIDER setting:
- "console" (default, development only): the message is written to the
  backend log instead of being sent. Codes are never returned via the API.
- "twilio": real SMS through the Twilio Messages API. Requires
  TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN and TWILIO_FROM_NUMBER.
"""

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

TWILIO_MESSAGES_URL = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"


def send_sms(phone: str, message: str) -> bool:
    """Send an SMS to ``phone`` (E.164). Returns True on success.

    Raises RuntimeError if the configured provider fails to deliver.
    """
    provider = settings.SMS_PROVIDER.lower()

    if provider == "console":
        logger.info("[SMS:console] To %s: %s", phone, message)
        return True

    if provider == "twilio":
        try:
            response = httpx.post(
                TWILIO_MESSAGES_URL.format(sid=settings.TWILIO_ACCOUNT_SID),
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                data={
                    "From": settings.TWILIO_FROM_NUMBER,
                    "To": phone,
                    "Body": message,
                },
                timeout=10.0,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.error("[SMS:twilio] Failed to send SMS to %s: %s", phone, exc)
            raise RuntimeError("Failed to send SMS via Twilio") from exc
        logger.info("[SMS:twilio] SMS sent to %s", phone)
        return True

    raise RuntimeError(f"Unknown SMS_PROVIDER: {settings.SMS_PROVIDER!r}")
