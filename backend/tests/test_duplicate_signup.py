"""Duplicate signup handling: unverified accounts resume with a fresh OTP,
verified accounts get a clear 409 instead of a generic error."""
import smtplib

from app.api.v1.endpoints import auth as donor_auth
from app.api.v1.endpoints import requester_auth
from app.core.database import SessionLocal
from app.models.donor import Donor
from app.models.requester import Requester
from app.models.verification_code import VerificationCode
from tests.conftest import post_json, unique_email
from tests.test_auth_flow import donor_payload, latest_code, requester_payload


def _verify(client, role, email):
    code = latest_code(email, role=role)
    path = "/api/v1/auth/verify-email" if role == "donor" else "/api/v1/requester-auth/verify-email"
    res = post_json(client, path, {"email": email, "code": code})
    assert res.status_code == 200, res.text


def _count(model, email):
    db = SessionLocal()
    try:
        return db.query(model).filter(model.email == email).count()
    finally:
        db.close()


def test_duplicate_unverified_requester_signup_resends_code(client):
    email = unique_email()
    first = post_json(client, "/api/v1/requester-auth/signup", requester_payload(email))
    assert first.status_code == 201, first.text

    again = post_json(client, "/api/v1/requester-auth/signup", requester_payload(email))
    assert again.status_code == 201, again.text
    assert "new verification code" in again.json()["message"]
    assert _count(Requester, email) == 1
    # A usable signup code exists for the resumed account.
    assert latest_code(email, role="requester")


def test_duplicate_verified_requester_signup_returns_409(client):
    email = unique_email()
    assert post_json(client, "/api/v1/requester-auth/signup", requester_payload(email)).status_code == 201
    _verify(client, "requester", email)

    again = post_json(client, "/api/v1/requester-auth/signup", requester_payload(email))
    assert again.status_code == 409, again.text
    assert again.json()["detail"] == "An account with this email already exists. Please sign in."


def test_duplicate_unverified_donor_signup_resends_code(client):
    email = unique_email()
    first = post_json(client, "/api/v1/auth/signup", donor_payload(email))
    assert first.status_code == 201, first.text

    again = post_json(client, "/api/v1/auth/signup", donor_payload(email))
    assert again.status_code == 201, again.text
    assert "new verification code" in again.json()["message"]
    assert _count(Donor, email) == 1
    assert latest_code(email, role="donor")


def test_duplicate_verified_donor_signup_returns_409(client):
    email = unique_email()
    assert post_json(client, "/api/v1/auth/signup", donor_payload(email)).status_code == 201
    _verify(client, "donor", email)

    again = post_json(client, "/api/v1/auth/signup", donor_payload(email))
    assert again.status_code == 409, again.text
    assert again.json()["detail"] == "An account with this email already exists. Please sign in."


def test_resume_signup_email_failure_keeps_existing_account(client, monkeypatch):
    email = unique_email()
    assert post_json(client, "/api/v1/requester-auth/signup", requester_payload(email)).status_code == 201

    def boom(*args, **kwargs):
        raise smtplib.SMTPException("down")

    monkeypatch.setattr(requester_auth, "send_otp_email", boom)
    again = post_json(client, "/api/v1/requester-auth/signup", requester_payload(email))
    assert again.status_code == 503, again.text
    assert _count(Requester, email) == 1
