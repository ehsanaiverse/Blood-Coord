import os
import tempfile
import uuid

# Test environment must be set before the app (and its settings) is imported.
_db_path = os.path.join(tempfile.mkdtemp(prefix="blood-coord-tests-"), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_path}"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789"
os.environ["REFRESH_SECRET_KEY"] = "test-refresh-key-for-pytest-only-9876543210"
# Never send real email/SMS from tests, even if backend/.env enables SMTP.
os.environ["EMAIL_PROVIDER"] = "console"
os.environ["SMS_PROVIDER"] = "console"
os.environ["SMTP_HOST"] = ""
os.environ["SMTP_FROM"] = ""
os.environ["SMTP_FROM_EMAIL"] = ""

import pytest
from fastapi.testclient import TestClient

from app import rate_limit
from app.main import app


def unique_email() -> str:
    return f"user-{uuid.uuid4().hex[:12]}@gmail.com"


def csrf_headers(client: TestClient) -> dict:
    token = client.cookies.get("csrf_token")
    return {"X-CSRF-Token": token} if token else {}


def post_json(client: TestClient, url: str, payload: dict):
    return client.post(url, json=payload, headers=csrf_headers(client))


def post_form(client: TestClient, url: str, data: dict):
    return client.post(url, data=data, headers=csrf_headers(client))


@pytest.fixture()
def client():
    rate_limit._data.clear()
    with TestClient(app) as test_client:
        # A GET first so the CSRF cookie is set for state-changing requests.
        test_client.get("/health")
        yield test_client
    rate_limit._data.clear()
