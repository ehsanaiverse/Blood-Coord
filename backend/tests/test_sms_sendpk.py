import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.services import sms


class FakeResponse:
    def __init__(self, text="OK ID:29346", status_code=200):
        self.text = text
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                "error", request=None, response=None
            )


@pytest.fixture()
def sendpk_settings(monkeypatch):
    monkeypatch.setattr(settings, "SMS_PROVIDER", "sendpk")
    monkeypatch.setattr(settings, "SENDPK_API_KEY", "test-api-key")
    monkeypatch.setattr(settings, "SENDPK_SENDER_ID", "8584")
    monkeypatch.setattr(settings, "SENDPK_TEMPLATE_ID", "")


def test_sendpk_posts_expected_form_data(monkeypatch, sendpk_settings):
    captured = {}

    def fake_post(url, data=None, timeout=None):
        captured["url"] = url
        captured["data"] = data
        return FakeResponse()

    monkeypatch.setattr(sms.httpx, "post", fake_post)
    message = "Your Blood-Coord verification code is 123456. It expires in 10 minutes."
    assert sms.send_sms("+923001234567", message) is True
    assert captured["url"] == "https://sendpk.com/api/sms.php"
    assert captured["data"] == {
        "api_key": "test-api-key",
        "sender": "8584",
        "mobile": "923001234567",
        "message": message,
    }


def test_sendpk_template_mode_sends_otp_variable(monkeypatch, sendpk_settings):
    monkeypatch.setattr(settings, "SENDPK_TEMPLATE_ID", "TPL-1")
    captured = {}

    def fake_post(url, data=None, timeout=None):
        captured["data"] = data
        return FakeResponse()

    monkeypatch.setattr(sms.httpx, "post", fake_post)
    sms.send_sms("+923001234567", "Your Blood-Coord verification code is 123456.")
    assert captured["data"]["template_id"] == "TPL-1"
    assert captured["data"]["message"] == '{"otp": "123456"}'


def test_sendpk_error_body_raises(monkeypatch, sendpk_settings):
    monkeypatch.setattr(
        sms.httpx, "post", lambda url, data=None, timeout=None: FakeResponse("8")
    )
    with pytest.raises(RuntimeError, match="SendPK rejected"):
        sms.send_sms("+923001234567", "code 123456")


def test_sendpk_requires_api_key_in_settings():
    with pytest.raises(ValidationError, match="SENDPK_API_KEY"):
        Settings(
            DATABASE_URL="sqlite:///./test.db",
            SECRET_KEY="a",
            REFRESH_SECRET_KEY="b",
            SMS_PROVIDER="sendpk",
            SENDPK_API_KEY="",
        )
