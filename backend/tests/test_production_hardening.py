"""Production hardening: verify-email logs the user in via cookies (no
password kept in browser storage), and forgot-password must not reveal
whether an email is registered."""
from tests.conftest import post_json, unique_email
from tests.test_auth_flow import donor_payload, latest_code, requester_payload


def test_verify_email_sets_session_cookie_donor(client):
    email = unique_email()
    assert post_json(client, "/api/v1/auth/signup", donor_payload(email)).status_code == 201
    code = latest_code(email, role="donor")
    res = post_json(client, "/api/v1/auth/verify-email", {"email": email, "code": code})
    assert res.status_code == 200, res.text
    # Session works immediately, no separate login with the password.
    me = client.get("/api/v1/donors/me")
    assert me.status_code == 200, me.text
    assert me.json()["email"] == email


def test_verify_email_sets_session_cookie_requester(client):
    email = unique_email()
    assert post_json(client, "/api/v1/requester-auth/signup", requester_payload(email)).status_code == 201
    code = latest_code(email, role="requester")
    res = post_json(client, "/api/v1/requester-auth/verify-email", {"email": email, "code": code})
    assert res.status_code == 200, res.text
    me = client.get("/api/v1/requesters/me")
    assert me.status_code == 200, me.text
    assert me.json()["email"] == email


def test_forgot_password_unknown_email_not_revealed_donor(client):
    res = post_json(client, "/api/v1/auth/forgot-password", {"email": unique_email()})
    assert res.status_code == 200, res.text
    assert "No account" not in res.text


def test_forgot_password_unknown_email_not_revealed_requester(client):
    res = post_json(client, "/api/v1/requester-auth/forgot-password", {"email": unique_email()})
    assert res.status_code == 200, res.text
    assert "No account" not in res.text
