import pytest
from pydantic import ValidationError

from app.core import email as otp_email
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


def _render_settings(**overrides) -> Settings:
    """The variables render.yaml defines, isolated from any local .env file."""
    values = dict(
        DATABASE_URL="sqlite:///./x.db",
        SECRET_KEY="a",
        REFRESH_SECRET_KEY="b",
        EMAIL_PROVIDER="smtp",
        SMTP_HOST="smtp.example.com",
        SMTP_USERNAME="user@example.com",
        SMTP_PASSWORD="app-password",
        SMTP_FROM="user@example.com",
        SMTP_FROM_EMAIL="",
    )
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_render_settings_send_otp_and_keep_codes_out_of_logs(monkeypatch, capsys, caplog):
    monkeypatch.delenv("EMAIL_LOG_TO_TERMINAL", raising=False)
    monkeypatch.setattr(otp_email, "settings", _render_settings())
    sent = []

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self, **kwargs):
            pass

        def login(self, *args):
            pass

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr(otp_email.smtplib, "SMTP", FakeSMTP)
    with caplog.at_level("INFO"):
        otp_email.send_otp_email("b@gmail.com", "123456", "signup")

    assert len(sent) == 1
    assert "user@example.com" in sent[0]["From"]
    assert "123456" in sent[0].get_body(("plain",)).get_content()
    assert "123456" not in capsys.readouterr().out
    assert "123456" not in caplog.text


def test_console_provider_never_opens_smtp(monkeypatch):
    monkeypatch.setattr(otp_email, "settings", _render_settings(EMAIL_PROVIDER="console"))

    def refuse(*args, **kwargs):
        raise AssertionError("console mode must not open an SMTP connection")

    monkeypatch.setattr(otp_email.smtplib, "SMTP", refuse)
    otp_email.send_otp_email("b@gmail.com", "123456", "signup")
