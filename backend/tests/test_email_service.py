import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.services import email as email_service


def test_console_provider_logs_and_returns_true(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "console")
    assert email_service.send_email("a@example.com", "Subject", "code 123456") is True


def test_smtp_provider_sends_via_smtplib(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "smtp")
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USERNAME", "user@example.com")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "app-password")
    monkeypatch.setattr(settings, "SMTP_FROM", "user@example.com")
    monkeypatch.setattr(settings, "SMTP_USE_TLS", True)

    captured = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            captured["host"] = host
            captured["port"] = port

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            captured["tls"] = True

        def login(self, username, password):
            captured["login"] = (username, password)

        def send_message(self, message):
            captured["message"] = message

    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)
    assert email_service.send_email("b@example.com", "Code", "Your code is 123456") is True
    assert captured["host"] == "smtp.example.com"
    assert captured["port"] == 587
    assert captured["tls"] is True
    assert captured["login"] == ("user@example.com", "app-password")
    assert captured["message"]["To"] == "b@example.com"
    assert "123456" in captured["message"].get_content()


def test_smtp_requires_credentials_in_settings():
    with pytest.raises(ValidationError, match="SMTP_HOST"):
        Settings(
            DATABASE_URL="sqlite:///./x.db",
            SECRET_KEY="a",
            REFRESH_SECRET_KEY="b",
            EMAIL_PROVIDER="smtp",
            SMTP_HOST="",
            SMTP_USERNAME="",
            SMTP_PASSWORD="",
            SMTP_FROM="",
        )


def test_mask_email():
    assert email_service.mask_email("ehsan@gmail.com") == "e***@gmail.com"


def test_test_suite_never_uses_real_email_or_sms_provider():
    """Guard: backend/.env may configure SMTP; tests must never send real mail."""
    from app.core.config import settings

    assert settings.EMAIL_PROVIDER == "console"
    assert settings.SMS_PROVIDER == "console"
