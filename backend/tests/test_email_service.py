import json
import traceback
from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError

from app.core import email as otp_email
from app.core.config import Settings, settings
from app.services import email as email_service
from tests.conftest import post_json, unique_email
from tests.test_otp_hardening import ROLES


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


BREVO_TEST_KEY = "test-brevo-key"


def _brevo_settings(**overrides) -> Settings:
    values = dict(
        EMAIL_PROVIDER="brevo",
        BREVO_API_KEY=BREVO_TEST_KEY,
        BREVO_SENDER_EMAIL="sender@example.com",
    )
    values.update(overrides)
    return _render_settings(**values)


@pytest.fixture()
def brevo(monkeypatch):
    """Brevo mode with real httpx on top of a fake network; SMTP is refused."""
    monkeypatch.delenv("EMAIL_LOG_TO_TERMINAL", raising=False)
    monkeypatch.delenv("BREVO_SENDER_NAME", raising=False)
    monkeypatch.setattr(otp_email, "settings", _brevo_settings())

    def refuse_smtp(*args, **kwargs):
        raise AssertionError("brevo mode must not open an SMTP connection")

    monkeypatch.setattr(otp_email.smtplib, "SMTP", refuse_smtp)
    monkeypatch.setattr(otp_email.smtplib, "SMTP_SSL", refuse_smtp)

    network = SimpleNamespace(
        requests=[],
        respond=lambda request: httpx.Response(201, json={"messageId": "<1@example.com>"}),
    )

    def handle_request(transport, request):
        network.requests.append(request)
        return network.respond(request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle_request)
    return network


@pytest.mark.parametrize(
    "purpose, subject",
    [
        ("signup", "Verify your BloodCoord account"),
        ("delete_account", "Confirm deletion of your BloodCoord account"),
        ("reset", "Reset your BloodCoord password"),
    ],
)
def test_brevo_posts_otp_email_to_https_api(brevo, purpose, subject):
    otp_email.send_otp_email("b@gmail.com", "123456", purpose)

    assert len(brevo.requests) == 1
    request = brevo.requests[0]
    assert request.method == "POST"
    assert str(request.url) == "https://api.brevo.com/v3/smtp/email"
    assert request.headers["api-key"] == BREVO_TEST_KEY
    assert request.headers["content-type"] == "application/json"
    assert request.headers["accept"] == "application/json"
    assert set(request.extensions["timeout"].values()) == {15}

    body = json.loads(request.content)
    assert body["sender"] == {"name": "BloodCoord", "email": "sender@example.com"}
    assert body["to"] == [{"email": "b@gmail.com"}]
    assert body["subject"] == subject
    assert "123456" in body["textContent"]
    assert "<html" in body["htmlContent"] and "123456" in body["htmlContent"]


def test_brevo_never_logs_the_code(brevo, capsys, caplog):
    with caplog.at_level("DEBUG"):
        otp_email.send_otp_email("b@gmail.com", "123456", "signup")

    assert len(brevo.requests) == 1
    assert "123456" not in capsys.readouterr().out
    assert "123456" not in caplog.text
    assert BREVO_TEST_KEY not in caplog.text


@pytest.mark.parametrize("status", [200, 400, 401, 429, 500])
def test_brevo_non_201_raises_with_status_but_no_secrets(brevo, status):
    # A hostile/verbose error body must not be copied into the exception.
    brevo.respond = lambda request: httpx.Response(status, text=f"{BREVO_TEST_KEY} 123456")

    with pytest.raises(OSError, match=str(status)) as error:
        otp_email.send_otp_email("b@gmail.com", "123456", "signup")

    assert BREVO_TEST_KEY not in str(error.value)
    assert "123456" not in str(error.value)


def test_brevo_network_error_raises_without_secrets_in_traceback(brevo):
    # httpx quotes the offending header value when a key has a stray newline.
    def fail(request):
        raise httpx.LocalProtocolError(f"Illegal header value b'{BREVO_TEST_KEY}'")

    brevo.respond = fail
    with pytest.raises(OSError) as error:
        otp_email.send_otp_email("b@gmail.com", "123456", "signup")

    logged = "".join(traceback.format_exception(error.value))
    assert "LocalProtocolError" in logged
    assert BREVO_TEST_KEY not in logged


@pytest.mark.parametrize("role", ROLES)
def test_brevo_failure_rolls_back_signup_with_503(client, brevo, role):
    base, payload, _ = ROLES[role]
    email = unique_email()
    accepted = brevo.respond
    brevo.respond = lambda request: httpx.Response(401, json={"code": "unauthorized"})
    failed = post_json(client, f"{base}/signup", payload(email))
    assert failed.status_code == 503, failed.text

    brevo.respond = accepted
    retry = post_json(client, f"{base}/signup", payload(email))
    assert retry.status_code == 201, retry.text


@pytest.mark.parametrize("missing", ["BREVO_API_KEY", "BREVO_SENDER_EMAIL"])
def test_brevo_requires_key_and_sender_in_settings(missing):
    with pytest.raises(ValidationError, match="are required when EMAIL_PROVIDER=brevo"):
        _brevo_settings(**{missing: ""})


def test_brevo_turns_terminal_code_logging_off_unless_explicitly_set(monkeypatch):
    monkeypatch.delenv("EMAIL_LOG_TO_TERMINAL", raising=False)
    assert _brevo_settings().EMAIL_LOG_TO_TERMINAL is False
    assert _brevo_settings(EMAIL_LOG_TO_TERMINAL=True).EMAIL_LOG_TO_TERMINAL is True


def test_brevo_malformed_api_key_raises_a_handled_error(monkeypatch, brevo):
    # A non-ASCII character picked up when pasting the key fails before sending.
    monkeypatch.setattr(otp_email.settings, "BREVO_API_KEY", BREVO_TEST_KEY + "\u200b")
    with pytest.raises(OSError):
        otp_email.send_otp_email("b@gmail.com", "123456", "signup")
