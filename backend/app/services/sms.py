"""SMS delivery for verification codes.

Provider is selected with the SMS_PROVIDER setting:
- "console" (default, development only): the message is written to the
  backend log instead of being sent. Codes are never returned via the API.
- "twilio": real SMS through the Twilio Messages API. Requires
  TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN and TWILIO_FROM_NUMBER.
  (Twilio free trials are unavailable in Pakistan.)
- "sendpk": real SMS through SendPK (Pakistani provider). Requires
  SENDPK_API_KEY; SENDPK_SENDER_ID defaults to the OTP short code 8584.
  If SENDPK_TEMPLATE_ID is set, the approved-template route is used and
  the 6-digit code is sent as the template's "otp" variable.
"""

import json
import logging
import re

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

TWILIO_MESSAGES_URL = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
SENDPK_SMS_URL = "https://sendpk.com/api/sms.php"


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

    if provider == "sendpk":
        # SendPK expects the recipient as 92XXXXXXXXXX (no leading +).
        mobile = phone.lstrip("+")
        data = {
            "api_key": settings.SENDPK_API_KEY,
            "sender": settings.SENDPK_SENDER_ID,
            "mobile": mobile,
            "message": message,
        }
        if settings.SENDPK_TEMPLATE_ID:
            # Approved-template route: message carries only variable values.
            match = re.search(r"\b(\d{6})\b", message)
            if not match:
                raise RuntimeError(
                    "SendPK template mode needs a 6-digit code in the message"
                )
            data["template_id"] = settings.SENDPK_TEMPLATE_ID
            data["message"] = json.dumps({"otp": match.group(1)})
        try:
            response = httpx.post(SENDPK_SMS_URL, data=data, timeout=10.0)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.error("[SMS:sendpk] Failed to send SMS to %s: %s", phone, exc)
            raise RuntimeError("Failed to send SMS via SendPK") from exc
        # Success body looks like "OK ID:29346"; anything else is an
        # error code (e.g. "8" = insufficient credit).
        body = response.text.strip()
        if not body.startswith("OK"):
            logger.error("[SMS:sendpk] SendPK rejected SMS to %s: %s", phone, body)
            raise RuntimeError(f"SendPK rejected the SMS: {body}")
        logger.info("[SMS:sendpk] SMS sent to %s (%s)", phone, body)
        return True

    raise RuntimeError(f"Unknown SMS_PROVIDER: {settings.SMS_PROVIDER!r}")
