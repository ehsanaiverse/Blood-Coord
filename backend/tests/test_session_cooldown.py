"""Role sessions must coexist in one browser, and the donor profile must
report cooldown donors as not eligible."""
from datetime import datetime, timezone

from app.core.database import SessionLocal
from app.models.donation_record import DonationRecord
from app.models.donor import Donor
from tests.conftest import post_form, post_json, unique_email
from tests.test_auth_flow import PASSWORD, donor_payload, latest_code, requester_payload


def _signup_verify_login(client, role, email):
    if role == "donor":
        assert post_json(client, "/api/v1/auth/signup", donor_payload(email)).status_code == 201
        code = latest_code(email, role="donor")
        assert post_json(client, "/api/v1/auth/verify-email", {"email": email, "code": code}).status_code == 200
        res = post_form(client, "/api/v1/auth/login", {"username": email, "password": PASSWORD})
    else:
        assert post_json(client, "/api/v1/requester-auth/signup", requester_payload(email)).status_code == 201
        code = latest_code(email, role="requester")
        assert post_json(client, "/api/v1/requester-auth/verify-email", {"email": email, "code": code}).status_code == 200
        res = post_form(client, "/api/v1/requester-auth/login", {"username": email, "password": PASSWORD})
    assert res.status_code == 200, res.text


def test_donor_and_requester_sessions_coexist(client):
    donor_email, requester_email = unique_email(), unique_email()
    _signup_verify_login(client, "donor", donor_email)
    _signup_verify_login(client, "requester", requester_email)

    # Signing in as requester must not kill the donor session, and vice versa.
    donor_me = client.get("/api/v1/donors/me")
    assert donor_me.status_code == 200, donor_me.text
    assert donor_me.json()["email"] == donor_email

    requester_me = client.get("/api/v1/requesters/me")
    assert requester_me.status_code == 200, requester_me.text
    assert requester_me.json()["email"] == requester_email


def test_donor_on_cooldown_reports_not_eligible(client):
    email = unique_email()
    _signup_verify_login(client, "donor", email)

    db = SessionLocal()
    try:
        donor = db.query(Donor).filter(Donor.email == email).one()
        db.add(DonationRecord(
            donor_id=donor.id, hospital="Haripur", blood_type="O+",
            units=1, recipient_name="Test",
            completed_at=datetime.now(timezone.utc),
        ))
        db.commit()
    finally:
        db.close()

    me = client.get("/api/v1/donors/me")
    assert me.status_code == 200, me.text
    assert me.json()["eligible_status"] is False
