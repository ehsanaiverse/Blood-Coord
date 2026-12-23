import smtplib

import pytest

from app.api.v1.endpoints import auth as donor_auth
from app.api.v1.endpoints import requester_auth
from tests.conftest import post_form, post_json, unique_email
from tests.test_auth_flow import PASSWORD, donor_payload, latest_code, requester_payload

ROLES = {
    "donor": ("/api/v1/auth", donor_payload, donor_auth),
    "requester": ("/api/v1/requester-auth", requester_payload, requester_auth),
}


def failing_send(*_args, **_kwargs):
    raise smtplib.SMTPException("simulated delivery failure")


@pytest.mark.parametrize("role", ROLES)
def test_verify_code_is_rate_limited_per_account(client, role):
    base, payload, _ = ROLES[role]
    email = unique_email()
    assert post_json(client, f"{base}/signup", payload(email)).status_code == 201
    code = latest_code(email, role=role)
    wrong = ("0" if code[0] != "0" else "1") + code[1:]

    statuses = [
        post_json(client, f"{base}/verify-email", {"email": email, "code": wrong}).status_code
        for _ in range(6)
    ]
    assert statuses[-1] == 429, statuses
    # Once locked out, even the correct code is refused.
    locked = post_json(client, f"{base}/verify-email", {"email": email, "code": code})
    assert locked.status_code == 429


@pytest.mark.parametrize("role", ROLES)
def test_login_before_email_verification_is_rejected(client, role):
    base, payload, _ = ROLES[role]
    email = unique_email()
    assert post_json(client, f"{base}/signup", payload(email)).status_code == 201

    login = post_form(client, f"{base}/login", {"username": email, "password": PASSWORD})
    assert login.status_code == 403, login.text
    assert "verif" in login.json()["detail"].lower()
    assert "access_token" not in login.text
    assert "access_token" not in client.cookies

    # Wrong password must still look like a normal bad login (no account leak).
    bad = post_form(client, f"{base}/login", {"username": email, "password": "WrongPass123!"})
    assert bad.status_code == 401


@pytest.mark.parametrize("role", ROLES)
def test_signup_email_failure_rolls_back_so_retry_works(client, monkeypatch, role):
    base, payload, module = ROLES[role]
    email = unique_email()
    monkeypatch.setattr(module, "send_otp_email", failing_send)
    failed = post_json(client, f"{base}/signup", payload(email))
    assert failed.status_code == 503, failed.text

    monkeypatch.setattr(module, "send_otp_email", lambda *a, **k: True)
    retry = post_json(client, f"{base}/signup", payload(email))
    assert retry.status_code == 201, retry.text


@pytest.mark.parametrize("role", ROLES)
def test_forgot_password_email_failure_is_503(client, monkeypatch, role):
    base, payload, module = ROLES[role]
    email = unique_email()
    assert post_json(client, f"{base}/signup", payload(email)).status_code == 201
    monkeypatch.setattr(module, "send_otp_email", failing_send)
    response = post_json(client, f"{base}/forgot-password", {"email": email})
    assert response.status_code == 503, response.text


@pytest.mark.parametrize("role", ROLES)
def test_resend_code_issues_new_working_code(client, monkeypatch, role):
    base, payload, module = ROLES[role]
    email = unique_email()
    assert post_json(client, f"{base}/signup", payload(email)).status_code == 201
    sent = []
    monkeypatch.setattr(module, "send_otp_email", lambda to, code, purpose: sent.append(code))

    resend = post_json(client, f"{base}/resend-code", {"email": email})
    assert resend.status_code == 200, resend.text
    code = latest_code(email, role=role)
    assert code not in resend.text
    assert sent == [code]

    verify = post_json(client, f"{base}/verify-email", {"email": email, "code": code})
    assert verify.status_code == 200, verify.text
    login = post_form(client, f"{base}/login", {"username": email, "password": PASSWORD})
    assert login.status_code == 200, login.text


@pytest.mark.parametrize("role", ROLES)
def test_resend_code_does_not_reveal_or_mail_unknown_and_verified(client, monkeypatch, role):
    base, payload, module = ROLES[role]
    sent = []
    monkeypatch.setattr(module, "send_otp_email", lambda to, code, purpose: sent.append(code))

    unknown = post_json(client, f"{base}/resend-code", {"email": unique_email()})
    assert unknown.status_code == 200
    assert sent == []

    email = unique_email()
    assert post_json(client, f"{base}/signup", payload(email)).status_code == 201
    sent.clear()
    code = latest_code(email, role=role)
    assert post_json(client, f"{base}/verify-email", {"email": email, "code": code}).status_code == 200
    again = post_json(client, f"{base}/resend-code", {"email": email})
    assert again.status_code == 200
    assert sent == []
    assert again.json() == unknown.json()


@pytest.mark.parametrize("role", ROLES)
def test_reset_password_after_verify_reset_code_step(client, role):
    """The UI calls verify-reset-code first, then reset-password with the same code."""
    base, payload, _ = ROLES[role]
    email = unique_email()
    assert post_json(client, f"{base}/signup", payload(email)).status_code == 201
    assert post_json(client, f"{base}/forgot-password", {"email": email}).status_code == 200
    code = latest_code(email, purpose="reset", role=role)

    checked = post_json(client, f"{base}/verify-reset-code", {"email": email, "code": code})
    assert checked.status_code == 200, checked.text
    reset = post_json(
        client,
        f"{base}/reset-password",
        {"email": email, "code": code, "new_password": "NewPassw0rd!"},
    )
    assert reset.status_code == 200, reset.text

    # The code is single-use: it cannot reset a password a second time.
    again = post_json(
        client,
        f"{base}/reset-password",
        {"email": email, "code": code, "new_password": "Another1Pass!"},
    )
    assert again.status_code == 400
