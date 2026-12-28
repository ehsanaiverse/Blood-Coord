from datetime import datetime, timedelta, timezone

from app.api.v1.endpoints import auth as donor_auth
from app.core.database import SessionLocal
from app.models.verification_code import VerificationCode
from tests.conftest import post_form, post_json, unique_email

PASSWORD = "Testpass123!"


def donor_payload(email: str) -> dict:
    return {
        "name": "Test Donor",
        "age": 25,
        "gender": "male",
        "blood_group": "O+",
        "email": email,
        "address": "Haripur",
        "password": PASSWORD,
        "confirm_password": PASSWORD,
    }


def requester_payload(email: str) -> dict:
    return {
        "name": "Test Requester",
        "email": email,
        "address": "Haripur",
        "password": PASSWORD,
        "confirm_password": PASSWORD,
    }


def latest_code(email: str, purpose: str = "signup", role: str = "donor") -> str:
    """Read the stored verification code from the DB (never from the API)."""
    db = SessionLocal()
    try:
        entry = (
            db.query(VerificationCode)
            .filter(
                VerificationCode.email == email,
                VerificationCode.purpose == purpose,
                VerificationCode.role == role,
            )
            .order_by(VerificationCode.created_at.desc())
            .first()
        )
        assert entry is not None
        return entry.code
    finally:
        db.close()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_donor_signup_verify_login(client):
    email = unique_email()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(email))
    assert signup.status_code == 201, signup.text
    code = latest_code(email)

    verify = post_json(
        client, "/api/v1/auth/verify-email", {"email": email, "code": code}
    )
    assert verify.status_code == 200, verify.text

    login = post_form(
        client, "/api/v1/auth/login", {"username": email, "password": PASSWORD}
    )
    assert login.status_code == 200, login.text
    assert login.json()["access_token"]


def test_requester_signup_verify_login(client):
    email = unique_email()
    signup = post_json(
        client, "/api/v1/requester-auth/signup", requester_payload(email)
    )
    assert signup.status_code == 201, signup.text
    code = latest_code(email, role="requester")

    verify = post_json(
        client,
        "/api/v1/requester-auth/verify-email",
        {"email": email, "code": code},
    )
    assert verify.status_code == 200, verify.text

    login = post_form(
        client,
        "/api/v1/requester-auth/login",
        {"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    assert login.json()["access_token"]


def test_wrong_verification_code_rejected(client):
    email = unique_email()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(email))
    assert signup.status_code == 201, signup.text
    code = latest_code(email)
    wrong = ("0" if code[0] != "0" else "1") + code[1:]

    verify = post_json(
        client, "/api/v1/auth/verify-email", {"email": email, "code": wrong}
    )
    assert verify.status_code == 400


def test_expired_verification_code_rejected(client):
    email = unique_email()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(email))
    assert signup.status_code == 201, signup.text
    code = latest_code(email)

    db = SessionLocal()
    try:
        entry = (
            db.query(VerificationCode)
            .filter(VerificationCode.email == email)
            .order_by(VerificationCode.created_at.desc())
            .first()
        )
        assert entry is not None
        entry.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()

    verify = post_json(
        client, "/api/v1/auth/verify-email", {"email": email, "code": code}
    )
    assert verify.status_code == 400


def test_signup_sends_code_by_email_not_in_response(client, monkeypatch):
    sent = []
    monkeypatch.setattr(
        donor_auth,
        "send_otp_email",
        lambda to, code, purpose: sent.append((to, code, purpose)),
    )
    email = unique_email()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(email))
    assert signup.status_code == 201, signup.text
    assert "verify_code" not in signup.json()
    assert email not in signup.text  # never echoed back
    code = latest_code(email)
    assert code not in signup.text
    assert len(sent) == 1
    assert sent[0][0] == email
    assert sent[0][1] == code


def test_forgot_password_sends_code_by_email_not_in_response(client, monkeypatch):
    email = unique_email()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(email))
    assert signup.status_code == 201, signup.text

    sent = []
    monkeypatch.setattr(
        donor_auth,
        "send_otp_email",
        lambda to, code, purpose: sent.append((to, code, purpose)),
    )
    response = post_json(
        client, "/api/v1/auth/forgot-password", {"email": email}
    )
    assert response.status_code == 200, response.text
    code = latest_code(email, purpose="reset")
    assert code not in response.text
    assert email not in response.text
    assert len(sent) == 1
    assert sent[0][0] == email
    assert sent[0][1] == code


def test_duplicate_email_rejected(client):
    # Unverified duplicate resumes signup with a fresh code (see
    # test_duplicate_signup.py); it must not create a second account.
    email = unique_email()
    first = post_json(
        client, "/api/v1/auth/signup", donor_payload(email)
    )
    assert first.status_code == 201, first.text
    second = post_json(
        client, "/api/v1/auth/signup", donor_payload(email.upper())
    )
    assert second.status_code == 201, second.text
    assert "new verification code" in second.json()["message"]


def test_invalid_email_rejected(client):
    payload = donor_payload("not-an-email")
    response = post_json(client, "/api/v1/auth/signup", payload)
    assert response.status_code == 422, response.text

