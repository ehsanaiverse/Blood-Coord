import uuid

from sqlalchemy import text

from app.core.database import SessionLocal
from app.crud.chat import backfill_thread_public_ids
from tests.conftest import post_json
from tests.test_donor_offer import logged_in_client, make_blood_request, offer


def _valid_uuid(value) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False


def test_thread_created_by_offer_has_public_id_and_messages_work(client):
    requester = logged_in_client("requester")
    donor = logged_in_client("donor", "B+")
    br = make_blood_request(requester, "B+")
    assert offer(donor, br["public_id"]).status_code == 201

    threads = donor.get("/api/v1/chat/threads").json()
    assert len(threads) == 1
    thread_id = threads[0]["public_id"]
    assert _valid_uuid(thread_id), thread_id  # was the string "None"

    sent = post_json(donor, f"/api/v1/chat/threads/{thread_id}/messages", {"content": "hello"})
    assert sent.status_code == 201, sent.text
    seen = requester.get(f"/api/v1/chat/threads/{thread_id}/messages").json()
    assert [m["content"] for m in seen] == ["hello"]


def test_open_chat_from_blood_request_id_returns_thread(client):
    """The Chat button only knows the blood request id (frontend chat-page fallback)."""
    requester = logged_in_client("requester")
    donor = logged_in_client("donor", "B+")
    br = make_blood_request(requester, "B+")
    assert offer(donor, br["public_id"]).status_code == 201

    res = post_json(donor, "/api/v1/chat/threads", {"request_public_id": br["public_id"]})
    assert res.status_code == 201, res.text
    assert _valid_uuid(res.json()["public_id"])


def test_backfill_assigns_public_id_to_legacy_threads(client):
    requester = logged_in_client("requester")
    donor = logged_in_client("donor", "B+")
    br = make_blood_request(requester, "B+")
    assert offer(donor, br["public_id"]).status_code == 201

    db = SessionLocal()
    try:
        db.execute(text("UPDATE chat_threads SET public_id = NULL"))
        db.commit()
        assert backfill_thread_public_ids(db) >= 1
        assert db.execute(text("SELECT COUNT(*) FROM chat_threads WHERE public_id IS NULL")).scalar() == 0
    finally:
        db.close()
