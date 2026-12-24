from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import post_form, post_json, unique_email
from tests.test_auth_flow import PASSWORD, donor_payload, latest_code, requester_payload


def logged_in_client(role: str, blood_group: str = "O+") -> TestClient:
    """A fresh client (own cookie jar) with a verified, logged-in user."""
    base = "/api/v1/auth" if role == "donor" else "/api/v1/requester-auth"
    c = TestClient(app)
    c.get("/health")
    email = unique_email()
    payload = donor_payload(email) if role == "donor" else requester_payload(email)
    if role == "donor":
        payload["blood_group"] = blood_group
    assert post_json(c, f"{base}/signup", payload).status_code == 201
    code = latest_code(email, role=role)
    assert post_json(c, f"{base}/verify-email", {"email": email, "code": code}).status_code == 200
    assert post_form(c, f"{base}/login", {"username": email, "password": PASSWORD}).status_code == 200
    return c


def make_blood_request(requester: TestClient, blood_type: str = "B+") -> dict:
    res = post_json(
        requester,
        "/api/v1/requests",
        {"blood_type": blood_type, "address": "Haripur", "hospital": "DHQ", "units_needed": 1},
    )
    assert res.status_code == 201, res.text
    return res.json()


def offer(donor: TestClient, blood_request_id: str):
    return post_json(
        donor, f"/api/v1/donor-requests/offer?blood_request_public_id={blood_request_id}", {}
    )


def test_donor_can_offer_to_matching_request(client):
    requester = logged_in_client("requester")
    donor = logged_in_client("donor", "B+")
    br = make_blood_request(requester, "B+")

    res = offer(donor, br["public_id"])
    assert res.status_code == 201, res.text
    assert res.json()["status"] == "ACCEPTED"
    assert res.json()["blood_request_public_id"] == br["public_id"]

    accepted = donor.get("/api/v1/donor-requests/accepted").json()
    assert [r["blood_request_public_id"] for r in accepted] == [br["public_id"]]
    connections = requester.get("/api/v1/donor-requests/connections").json()
    assert [r["blood_request_public_id"] for r in connections] == [br["public_id"]]


def test_donor_offer_is_idempotent(client):
    requester = logged_in_client("requester")
    donor = logged_in_client("donor", "B+")
    br = make_blood_request(requester, "B+")
    first = offer(donor, br["public_id"])
    second = offer(donor, br["public_id"])
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["public_id"] == second.json()["public_id"]


def test_donor_offer_rejects_incompatible_blood_group(client):
    requester = logged_in_client("requester")
    donor = logged_in_client("donor", "A+")  # A+ cannot give to a B+ patient
    br = make_blood_request(requester, "B+")
    assert offer(donor, br["public_id"]).status_code == 403


def test_donor_offer_unknown_request_is_404(client):
    donor = logged_in_client("donor", "B+")
    assert offer(donor, "00000000-0000-0000-0000-000000000000").status_code == 404


def test_requester_cannot_use_donor_offer(client):
    requester = logged_in_client("requester")
    br = make_blood_request(requester, "B+")
    # No donor session cookie: unauthenticated for the donor endpoint.
    assert offer(requester, br["public_id"]).status_code in (401, 403)
