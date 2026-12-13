from datetime import datetime, timedelta, timezone

from app.api.v1.endpoints import auth as donor_auth
from app.core.database import SessionLocal
from app.models.verification_code import VerificationCode
from tests.conftest import post_form, post_json, unique_email, unique_phone

PASSWORD = "testpass123"


def donor_payload(phone: str, email: str | None = None) -> dict:
    return {
        "name": "Test Donor",
        "age": 25,
        "gender": "male",
        "blood_group": "O+",
        "phone_number": phone,
        "email": email or unique_email(),
        "address": "Haripur",
        "password": PASSWORD,
    }


def requester_payload(phone: str, email: str | None = None) -> dict:
    return {
        "name": "Test Requester",
        "phone_number": phone,
        "email": email or unique_email(),
        "address": "Haripur",
        "password": PASSWORD,
    }


def latest_code(phone: str, purpose: str = "signup", role: str = "donor") -> str:
    """Read the stored verification code from the DB (never from the API)."""
    db = SessionLocal()
    try:
        entry = (
            db.query(VerificationCode)
            .filter(
                VerificationCode.phone_number == phone,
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
    phone = unique_phone()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(phone))
    assert signup.status_code == 201, signup.text
    code = latest_code(phone)

    verify = post_json(
        client, "/api/v1/auth/verify-phone", {"phone_number": phone, "code": code}
    )
    assert verify.status_code == 200, verify.text

    login = post_form(
        client, "/api/v1/auth/login", {"username": phone, "password": PASSWORD}
    )
    assert login.status_code == 200, login.text
    assert login.json()["access_token"]


def test_requester_signup_verify_login(client):
    phone = unique_phone()
    signup = post_json(
        client, "/api/v1/requester-auth/signup", requester_payload(phone)
    )
    assert signup.status_code == 201, signup.text
    code = latest_code(phone, role="requester")

    verify = post_json(
        client,
        "/api/v1/requester-auth/verify-phone",
        {"phone_number": phone, "code": code},
    )
    assert verify.status_code == 200, verify.text

    login = post_form(
        client,
        "/api/v1/requester-auth/login",
        {"username": phone, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    assert login.json()["access_token"]


def test_wrong_verification_code_rejected(client):
    phone = unique_phone()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(phone))
    assert signup.status_code == 201, signup.text
    code = latest_code(phone)
    wrong = ("0" if code[0] != "0" else "1") + code[1:]

    verify = post_json(
        client, "/api/v1/auth/verify-phone", {"phone_number": phone, "code": wrong}
    )
    assert verify.status_code == 400


def test_expired_verification_code_rejected(client):
    phone = unique_phone()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(phone))
    assert signup.status_code == 201, signup.text
    code = latest_code(phone)

    db = SessionLocal()
    try:
        entry = (
            db.query(VerificationCode)
            .filter(VerificationCode.phone_number == phone)
            .order_by(VerificationCode.created_at.desc())
            .first()
        )
        assert entry is not None
        entry.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()

    verify = post_json(
        client, "/api/v1/auth/verify-phone", {"phone_number": phone, "code": code}
    )
    assert verify.status_code == 400


def test_signup_sends_code_by_email_not_in_response(client, monkeypatch):
    sent = []
    monkeypatch.setattr(
        donor_auth,
        "send_email",
        lambda to, subject, body: sent.append((to, subject, body)) or True,
    )
    phone = unique_phone()
    email = unique_email()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(phone, email))
    assert signup.status_code == 201, signup.text
    assert "verify_code" not in signup.json()
    assert email not in signup.text  # only masked form may appear
    code = latest_code(phone)
    assert code not in signup.text
    assert len(sent) == 1
    assert sent[0][0] == email
    assert code in sent[0][2]


def test_forgot_password_sends_code_by_email_not_in_response(client, monkeypatch):
    phone = unique_phone()
    email = unique_email()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(phone, email))
    assert signup.status_code == 201, signup.text

    sent = []
    monkeypatch.setattr(
        donor_auth,
        "send_email",
        lambda to, subject, body: sent.append((to, subject, body)) or True,
    )
    response = post_json(
        client, "/api/v1/auth/forgot-password", {"phone_number": phone}
    )
    assert response.status_code == 200, response.text
    code = latest_code(phone, purpose="reset")
    assert code not in response.text
    assert email not in response.text  # masked only
    assert len(sent) == 1
    assert sent[0][0] == email
    assert code in sent[0][2]


def test_duplicate_email_rejected(client):
    email = unique_email()
    first = post_json(
        client, "/api/v1/auth/signup", donor_payload(unique_phone(), email)
    )
    assert first.status_code == 201, first.text
    second = post_json(
        client, "/api/v1/auth/signup", donor_payload(unique_phone(), email.upper())
    )
    assert second.status_code == 400, second.text


def test_invalid_email_rejected(client):
    payload = donor_payload(unique_phone(), "not-an-email")
    response = post_json(client, "/api/v1/auth/signup", payload)
    assert response.status_code == 422, response.text

