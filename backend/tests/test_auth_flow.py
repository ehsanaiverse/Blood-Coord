from datetime import datetime, timedelta, timezone

from app.core.database import SessionLocal
from app.models.verification_code import VerificationCode
from tests.conftest import post_form, post_json, unique_phone

PASSWORD = "testpass123"


def donor_payload(phone: str) -> dict:
    return {
        "name": "Test Donor",
        "age": 25,
        "gender": "male",
        "blood_group": "O+",
        "phone_number": phone,
        "address": "Haripur",
        "password": PASSWORD,
    }


def requester_payload(phone: str) -> dict:
    return {
        "name": "Test Requester",
        "phone_number": phone,
        "address": "Haripur",
        "password": PASSWORD,
    }


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_donor_signup_verify_login(client):
    phone = unique_phone()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(phone))
    assert signup.status_code == 201, signup.text
    code = signup.json()["verify_code"]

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
    code = signup.json()["verify_code"]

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
    code = signup.json()["verify_code"]
    wrong = ("0" if code[0] != "0" else "1") + code[1:]

    verify = post_json(
        client, "/api/v1/auth/verify-phone", {"phone_number": phone, "code": wrong}
    )
    assert verify.status_code == 400


def test_expired_verification_code_rejected(client):
    phone = unique_phone()
    signup = post_json(client, "/api/v1/auth/signup", donor_payload(phone))
    assert signup.status_code == 201, signup.text
    code = signup.json()["verify_code"]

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
