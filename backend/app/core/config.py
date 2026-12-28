# env vars, settings

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    DATABASE_URL: str = ""
    SECRET_KEY: str = ""
    REFRESH_SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30  # 30 minutes (short-lived)
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    COOKIE_SECURE: bool = False  # Set True in production (HTTPS)
    COOKIE_SAMESITE: str = "lax"  # Set "none" if frontend and backend are on different domains (with COOKIE_SECURE=True)
    COOKIE_DOMAIN: str | None = None
    # Email delivery for verification codes:
    # "auto" sends via SMTP when SMTP_HOST and a sender are set, else prints
    # to the terminal; "console" never sends; "smtp" requires full SMTP
    # settings; "brevo" (production) sends through Brevo's HTTPS API, for hosts
    # such as Render's free tier that block outbound SMTP ports.
    EMAIL_PROVIDER: str = "auto"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    # SMTP_FROM (Render) and SMTP_FROM_EMAIL are interchangeable.
    SMTP_FROM: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "BloodCoord"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    BREVO_API_KEY: str = ""
    BREVO_SENDER_EMAIL: str = ""
    BREVO_SENDER_NAME: str = "BloodCoord"
    RESEND_API_KEY: str = ""
    EMAIL_LOG_TO_TERMINAL: bool = True
    # SMS delivery (alternative channel, not used for OTP by default):
    # "console" logs the message, "sendpk" / "twilio" send real SMS.
    SMS_PROVIDER: str = "console"
    SENDPK_API_KEY: str = ""
    SENDPK_SENDER_ID: str = "8584"
    SENDPK_TEMPLATE_ID: str = ""
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""
    UPSTASH_REDIS_REST_URL: str = ""
    UPSTASH_REDIS_REST_TOKEN: str = ""

    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def _validate_required_settings(self) -> "Settings":
        errors = []
        self.SMTP_FROM_EMAIL = self.SMTP_FROM_EMAIL or self.SMTP_FROM
        self.SMTP_FROM = self.SMTP_FROM or self.SMTP_FROM_EMAIL
        # Real-email modes must not write live OTP codes to the logs by default.
        if self.EMAIL_PROVIDER.lower() in ("smtp", "brevo") and "EMAIL_LOG_TO_TERMINAL" not in self.model_fields_set:
            self.EMAIL_LOG_TO_TERMINAL = False
        if not self.DATABASE_URL:
            errors.append("DATABASE_URL is required")
        if not self.SECRET_KEY:
            errors.append("SECRET_KEY is required")
        if not self.REFRESH_SECRET_KEY:
            errors.append("REFRESH_SECRET_KEY is required — use a different value than SECRET_KEY")
        if self.EMAIL_PROVIDER.lower() == "smtp" and not (
            self.SMTP_HOST and self.SMTP_USERNAME and self.SMTP_PASSWORD and self.SMTP_FROM
        ):
            errors.append(
                "SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD and SMTP_FROM "
                "are required when EMAIL_PROVIDER=smtp"
            )
        if self.EMAIL_PROVIDER.lower() == "brevo" and not (
            self.BREVO_API_KEY and self.BREVO_SENDER_EMAIL
        ):
            errors.append(
                "BREVO_API_KEY and BREVO_SENDER_EMAIL "
                "are required when EMAIL_PROVIDER=brevo"
            )
        if self.SMS_PROVIDER.lower() == "sendpk" and not self.SENDPK_API_KEY:
            errors.append("SENDPK_API_KEY is required when SMS_PROVIDER=sendpk")
        if self.SMS_PROVIDER.lower() == "twilio" and not (
            self.TWILIO_ACCOUNT_SID and self.TWILIO_AUTH_TOKEN and self.TWILIO_FROM_NUMBER
        ):
            errors.append(
                "TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN and TWILIO_FROM_NUMBER "
                "are required when SMS_PROVIDER=twilio"
            )
        if errors:
            raise ValueError("; ".join(errors))
        if self.DATABASE_URL.startswith("postgres://"):
            self.DATABASE_URL = self.DATABASE_URL.replace("postgres://", "postgresql://", 1)
        if self.ACCESS_TOKEN_EXPIRE_MINUTES < 30:
            self.ACCESS_TOKEN_EXPIRE_MINUTES = 30
        return self


settings = Settings()
