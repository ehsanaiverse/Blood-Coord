import html
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


class EmailDeliveryError(OSError):
    """Brevo send failed. An OSError because callers handle smtplib failures as such."""


def _build_otp_html(code: str, purpose: str) -> str:
    safe_code = html.escape(code)
    is_signup = purpose == "signup"
    is_delete = purpose == "delete_account"

    if is_signup:
        badge_text = "Email Verification"
        heading = "Verify your email address"
        intro = (
            "Thank you for registering with BloodCoord. Use the verification code below "
            "to confirm your email address and activate your account."
        )
        footer_note = (
            "If you did not create a BloodCoord account, you can safely ignore this email."
        )
    elif is_delete:
        badge_text = "Account Deletion"
        heading = "Confirm account deletion"
        intro = (
            "We received a request to delete your BloodCoord account. Enter the "
            "verification code below to confirm that it was you. This action is permanent."
        )
        footer_note = (
            "If you did not request account deletion, you can safely ignore this email — "
            "your account remains secure."
        )
    else:
        badge_text = "Password Reset"
        heading = "Reset your password"
        intro = (
            "We received a request to reset your BloodCoord password. Enter the "
            "verification code below to choose a new password."
        )
        footer_note = (
            "If you did not request a password reset, you can safely ignore this email — "
            "your account remains secure."
        )

    return f"""\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(heading)} — BloodCoord</title>
</head>
<body style="margin:0;padding:0;background-color:#f2f0e9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;color:#1a1410;-webkit-font-smoothing:antialiased;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#f2f0e9;padding:32px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:540px;background-color:#fbf9f6;border:1px solid #e2ddd3;border-radius:14px;overflow:hidden;box-shadow:0 8px 24px rgba(26,20,16,0.06);">
          <!-- Top Accent Bar -->
          <tr>
            <td style="height:4px;background-color:#a32a2a;font-size:0;line-height:0;">&nbsp;</td>
          </tr>

          <!-- Brand Header -->
          <tr>
            <td style="padding:28px 32px 20px 32px;border-bottom:1px solid #ece7dd;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr>
                  <td align="left" style="vertical-align:middle;">
                    <span style="display:inline-block;width:32px;height:32px;line-height:32px;text-align:center;background-color:#a32a2a;color:#ffffff;font-weight:700;font-size:16px;border-radius:8px;vertical-align:middle;">B</span>
                    <span style="margin-left:10px;font-size:19px;font-weight:700;letter-spacing:-0.02em;color:#1a1410;vertical-align:middle;">Blood<span style="color:#a32a2a;">Coord</span></span>
                  </td>
                  <td align="right" style="vertical-align:middle;">
                    <span style="display:inline-block;padding:4px 10px;background-color:#fcf1ed;border:1px solid #f2cfc6;border-radius:999px;font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#8c1f1f;">{html.escape(badge_text)}</span>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Main Content -->
          <tr>
            <td style="padding:32px 32px 28px 32px;">
              <h1 style="margin:0 0 12px 0;font-size:22px;font-weight:700;line-height:1.3;letter-spacing:-0.02em;color:#1a1410;">
                {html.escape(heading)}
              </h1>
              <p style="margin:0 0 24px 0;font-size:15px;line-height:1.6;color:#5c4d42;">
                {html.escape(intro)}
              </p>

              <!-- OTP Code Box -->
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 24px 0;">
                <tr>
                  <td align="center" style="background-color:#f6f2ec;border:1px solid #ddd2c2;border-radius:12px;padding:22px 16px;">
                    <div style="font-size:11px;font-weight:700;letter-spacing:0.14em;text-transform:uppercase;color:#7a6a5d;margin-bottom:8px;">
                      One-Time Verification Code
                    </div>
                    <div style="font-family:'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace;font-size:34px;font-weight:700;letter-spacing:0.28em;color:#1a1410;padding-left:0.28em;">
                      {safe_code}
                    </div>
                  </td>
                </tr>
              </table>

              <p style="margin:0 0 10px 0;font-size:13px;line-height:1.5;color:#5c4d42;">
                This code expires in <strong style="color:#1a1410;">2 minutes</strong>. For your security, never share this code with anyone.
              </p>
              <p style="margin:0;font-size:13px;line-height:1.5;color:#7a6a5d;">
                {html.escape(footer_note)}
              </p>
            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td style="padding:18px 32px;background-color:#f6f2ec;border-top:1px solid #ece7dd;">
              <p style="margin:0;font-size:12px;line-height:1.5;color:#7a6a5d;">
                Sent by <strong style="color:#40342b;">BloodCoord</strong> &middot; Blood Donation Coordination Platform
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


def _build_otp_text(code: str, purpose: str) -> str:
    if purpose == "signup":
        heading = "Verify your BloodCoord email"
    elif purpose == "delete_account":
        heading = "Confirm deletion of your BloodCoord account"
    else:
        heading = "Reset your BloodCoord password"
    return (
        f"{heading}\n\n"
        f"Your one-time verification code is: {code}\n\n"
        "This code expires in 2 minutes. For your security, do not share it with anyone."
    )


def _log_otp_to_terminal(email: str, code: str, purpose: str, smtp_configured: bool) -> None:
    mode = "SMTP + Terminal" if smtp_configured else "Terminal Only (SMTP not configured)"
    banner = (
        f"\n{'=' * 56}\n"
        f"  BloodCoord OTP [{purpose.upper()}] ({mode})\n"
        f"  To   : {email}\n"
        f"  Code : {code}\n"
        f"{'=' * 56}\n"
    )
    print(banner, flush=True)
    logger.info("[EMAIL OTP] purpose=%s email=%s code=%s", purpose, email, code)


def _send_via_brevo(
    to_email: str,
    subject: str,
    html_content: str,
    text_content: str,
) -> None:
    from_email = settings.BREVO_SENDER_EMAIL or settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME
    payload = {
        "sender": {
            "name": settings.BREVO_SENDER_NAME or settings.SMTP_FROM_NAME or "BloodCoord",
            "email": from_email,
        },
        "to": [{"email": to_email}],
        "subject": subject,
        "htmlContent": html_content,
        "textContent": text_content,
    }
    try:
        response = httpx.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={
                "api-key": settings.BREVO_API_KEY.strip(),
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json=payload,
            timeout=15.0,
        )
    except UnicodeEncodeError:
        logger.error("Brevo API key contains invalid characters")
        raise EmailDeliveryError("Brevo email delivery failed: malformed API key") from None
    except httpx.HTTPError as exc:
        logger.error("Brevo network error: %s", type(exc).__name__)
        raise EmailDeliveryError(
            f"Brevo email delivery failed: {type(exc).__name__}"
        ) from None
    if response.status_code != 201:
        logger.error("Brevo API error %s", response.status_code)
        raise EmailDeliveryError(f"Brevo email delivery failed ({response.status_code})")


def _send_via_resend(
    to_email: str,
    subject: str,
    html_content: str,
    text_content: str,
) -> None:
    from_email = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME
    sender = (
        f"{settings.SMTP_FROM_NAME} <{from_email}>"
        if settings.SMTP_FROM_NAME
        else from_email
    )
    response = httpx.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {settings.RESEND_API_KEY.strip()}",
            "Content-Type": "application/json",
        },
        json={
            "from": sender,
            "to": [to_email],
            "subject": subject,
            "html": html_content,
            "text": text_content,
        },
        timeout=15.0,
    )
    if response.status_code >= 400:
        logger.error("Resend API error %s: %s", response.status_code, response.text)
        raise OSError(f"Resend email delivery failed ({response.status_code})")


def send_otp_email(email: str, code: str, purpose: str) -> None:
    provider = (settings.EMAIL_PROVIDER or "auto").strip().lower()
    if provider == "console":
        _log_otp_to_terminal(email, code, purpose, False)
        return

    brevo_configured = bool(settings.BREVO_API_KEY.strip())
    resend_configured = bool(settings.RESEND_API_KEY.strip())
    smtp_configured = bool(settings.SMTP_HOST and settings.SMTP_FROM_EMAIL)

    use_brevo = provider == "brevo" or (provider == "auto" and brevo_configured)
    use_resend = provider == "resend" or (
        provider == "auto" and not brevo_configured and resend_configured
    )
    use_smtp = provider == "smtp" or (
        provider == "auto" and not use_brevo and not use_resend and smtp_configured
    )
    will_send = use_brevo or use_resend or use_smtp

    if settings.EMAIL_LOG_TO_TERMINAL or not will_send:
        _log_otp_to_terminal(email, code, purpose, will_send)

    if not will_send:
        return

    if purpose == "signup":
        subject = "Verify your BloodCoord account"
    elif purpose == "delete_account":
        subject = "Confirm deletion of your BloodCoord account"
    else:
        subject = "Reset your BloodCoord password"

    text_body = _build_otp_text(code, purpose)
    html_body = _build_otp_html(code, purpose)

    if use_brevo:
        _send_via_brevo(email, subject, html_body, text_body)
        return

    if use_resend:
        _send_via_resend(email, subject, html_body, text_body)
        return

    if not use_smtp:
        return

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = (
        formataddr((settings.SMTP_FROM_NAME, settings.SMTP_FROM_EMAIL))
        if settings.SMTP_FROM_NAME
        else settings.SMTP_FROM_EMAIL
    )
    message["To"] = email
    message.set_content(_build_otp_text(code, purpose))
    message.add_alternative(_build_otp_html(code, purpose), subtype="html")

    ssl_context = ssl.create_default_context()
    smtp_password = settings.SMTP_PASSWORD.replace(" ", "")
    if settings.SMTP_USE_SSL or settings.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=15,
            context=ssl_context,
        ) as smtp:
            if settings.SMTP_USERNAME:
                smtp.login(settings.SMTP_USERNAME, smtp_password)
            smtp.send_message(message)
        return

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.starttls(context=ssl_context)
        if settings.SMTP_USERNAME:
            smtp.login(settings.SMTP_USERNAME, smtp_password)
        smtp.send_message(message)
