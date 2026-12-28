"""Integration tests for donation history, cooldown and requester deletion."""

import atexit
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

# Share one temp DB across test modules: the SQLAlchemy engine is created once
# at first import, so a module-specific DATABASE_URL would be ignored by later
# modules. Cleanup is deferred until process exit (after engine.dispose()) so
# SQLite never sees its database file deleted underneath an open connection.
_TMP_DIR = Path(
    os.environ.get("BLOOD_COORD_TEST_TMP")
    or tempfile.mkdtemp(prefix="blood_coord_test_")
)
os.environ["BLOOD_COORD_TEST_TMP"] = str(_TMP_DIR)
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DIR / 'test.db'}"
os.environ["SECRET_KEY"] = "test-secret"
os.environ["REFRESH_SECRET_KEY"] = "test-refresh-secret"
os.environ["SMTP_HOST"] = ""
os.environ["SMTP_FROM_EMAIL"] = ""
# Never hit the live Upstash/Redis instance from tests: its counters persist
# across runs (5 attempts / 5 min) and cause flaky 429s on repeated local runs.
os.environ["UPSTASH_REDIS_REST_URL"] = ""
os.environ["UPSTASH_REDIS_REST_TOKEN"] = ""
os.environ["REDIS_URL"] = ""

import app.main as main_module  # noqa: E402
import app.rate_limit as rate_limit  # noqa: E402
import app.api.v1.endpoints.requests as requests_endpoint  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.crud.donor import get_last_donation_date  # noqa: E402
from app.models.blood_request import BloodRequest  # noqa: E402
from app.models.donor import Donor  # noqa: E402
from app.models.donor_request import DonorRequest  # noqa: E402
from app.models.donation_record import DonationRecord  # noqa: E402
from app.models.requester import Requester  # noqa: E402
from app.services.matching import donors_on_cooldown, find_matching_requests_for_donor  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

rate_limit.RATE_LIMIT_FILE = _TMP_DIR / "test_donation_history_rate_limit.json"
rate_limit._data = {}


def _cleanup_test_files():
    engine.dispose()
    shutil.rmtree(_TMP_DIR, ignore_errors=True)


atexit.register(_cleanup_test_files)

class DonationHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # TestClient sends bearer tokens instead of browser CSRF cookies.
        cls._original_middleware = main_module.app.user_middleware
        main_module.app.user_middleware = [
            m for m in main_module.app.user_middleware if "CSRF" not in str(m.cls)
        ]
        main_module.app.middleware_stack = main_module.app.build_middleware_stack()

    @classmethod
    def tearDownClass(cls):
        main_module.app.user_middleware = cls._original_middleware
        main_module.app.middleware_stack = main_module.app.build_middleware_stack()

    def setUp(self):
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        rate_limit._data = {}
        self.db = SessionLocal()
        self.client = TestClient(main_module.app, raise_server_exceptions=False)
        self.password = hash_password("Strong1!")

    def tearDown(self):
        self.db.close()

    def _headers(self, bearer_token: str) -> dict:
        return {"Authorization": f"Bearer {bearer_token}"}

    def _create_donor(self, name="Alice", email="alice@gmail.com"):
        donor = Donor(
            name=name, age=25, gender="female", blood_group="O+", email=email,
            address="Main St", hashed_password=self.password, email_verified=True,
        )
        self.db.add(donor)
        self.db.commit()
        self.db.refresh(donor)
        return donor, create_access_token({"sub": str(donor.public_id), "role": "donor"})

    def _create_requester(self, name="Rita", email="rita@gmail.com"):
        requester = Requester(
            name=name, email=email, address="Main St",
            hashed_password=self.password, email_verified=True,
        )
        self.db.add(requester)
        self.db.commit()
        self.db.refresh(requester)
        return requester, create_access_token({"sub": str(requester.public_id), "role": "requester"})

    def _create_request(self, requester_id, hospital="H1"):
        request = BloodRequest(
            requester_id=requester_id, blood_type="O+", address="Main St",
            hospital=hospital, units_needed=1, urgency="NORMAL", status="PENDING",
        )
        self.db.add(request)
        self.db.commit()
        self.db.refresh(request)
        return request

    def _fulfill(self, request, donor, requester_token):
        dr = DonorRequest(
            blood_request_id=request.id, requester_id=request.requester_id,
            donor_id=donor.id, status="ACCEPTED",
        )
        self.db.add(dr)
        self.db.commit()
        response = self.client.patch(
            f"/api/v1/requests/{request.public_id}/status",
            json={"status": "FULFILLED", "donor_public_id": str(donor.public_id)},
            headers=self._headers(requester_token),
        )
        self.assertEqual(response.status_code, 200, response.text)
        return dr

    def test_donor_history_and_cooldown_survive_requester_deletion(self):
        donor, donor_token = self._create_donor()
        requester, requester_token = self._create_requester()
        requester_id = requester.id
        request = self._create_request(requester_id)
        self._fulfill(request, donor, requester_token)

        history = self.client.get(
            "/api/v1/donors/me/donation-history", headers=self._headers(donor_token)
        )
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json()), 1)
        self.assertEqual(history.json()[0]["hospital"], "H1")
        self.assertEqual(history.json()[0]["recipient"], "Rita")

        captured = {}

        def fake_send(email, code, purpose):
            captured["code"] = code

        with patch("app.api.v1.endpoints.requester_auth.send_otp_email", side_effect=fake_send):
            send = self.client.post(
                "/api/v1/requester-auth/request-account-deletion",
                headers=self._headers(requester_token),
            )
            self.assertEqual(send.status_code, 200, send.text)
            confirm = self.client.post(
                "/api/v1/requester-auth/confirm-account-deletion",
                json={"code": captured["code"]},
                headers=self._headers(requester_token),
            )
            self.assertEqual(confirm.status_code, 200, confirm.text)

        self.assertIsNone(
            self.db.query(Requester).filter(Requester.id == requester_id).first()
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/donors/me/donation-history", headers=self._headers(donor_token)
            ).json(),
            history.json(),
        )
        self.assertEqual(get_last_donation_date(self.db, donor.id), date.today())
        self.assertIn(donor.id, donors_on_cooldown(self.db))

        other_requester, _ = self._create_requester("Sam", "sam@gmail.com")
        open_request = self._create_request(other_requester.id, hospital="H2")
        self.assertEqual(find_matching_requests_for_donor(self.db, donor), [])
        self.assertEqual(
            self.client.post(
                f"/api/v1/donors/me/matching-requests/{open_request.public_id}/respond",
                json={"action": "ACCEPT"},
                headers=self._headers(donor_token),
            ).status_code,
            404,
        )

    def test_cooldown_blocks_resend_to_recent_donor(self):
        donor, _ = self._create_donor()
        requester, requester_token = self._create_requester()
        fulfilled = self._create_request(requester.id, "H1")
        self._fulfill(fulfilled, donor, requester_token)

        open_request = self._create_request(requester.id, "H2")
        rejected = DonorRequest(
            blood_request_id=open_request.id, requester_id=requester.id,
            donor_id=donor.id, status="REJECTED",
        )
        self.db.add(rejected)
        self.db.commit()

        response = self.client.post(
            f"/api/v1/requests/{open_request.public_id}/notify-donors",
            json={"donor_public_ids": [str(donor.public_id)]},
            headers=self._headers(requester_token),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["notified"], 0)
        self.db.refresh(rejected)
        self.assertEqual(rejected.status, "REJECTED")

    def test_failed_fulfillment_leaves_request_uncommitted(self):
        donor, _ = self._create_donor()
        requester, requester_token = self._create_requester()
        request = self._create_request(requester.id)
        dr = DonorRequest(
            blood_request_id=request.id, requester_id=requester.id,
            donor_id=donor.id, status="ACCEPTED",
        )
        self.db.add(dr)
        self.db.commit()

        def fail(*args, **kwargs):
            raise RuntimeError("boom")

        with patch.object(requests_endpoint, "record_donation", side_effect=fail):
            response = self.client.patch(
                f"/api/v1/requests/{request.public_id}/status",
                json={"status": "FULFILLED", "donor_public_id": str(donor.public_id)},
                headers=self._headers(requester_token),
            )
        self.assertEqual(response.status_code, 500)
        self.db.refresh(request)
        self.db.refresh(dr)
        self.assertEqual(request.status, "PENDING")
        self.assertEqual(dr.status, "ACCEPTED")
        self.assertEqual(self.db.query(DonationRecord).count(), 0)

    def test_resend_refreshes_timestamp_and_old_complete_route_is_gone(self):
        donor, donor_token = self._create_donor()
        requester, requester_token = self._create_requester()
        request = self._create_request(requester.id)
        rejected = DonorRequest(
            blood_request_id=request.id, requester_id=requester.id,
            donor_id=donor.id, status="REJECTED",
        )
        self.db.add(rejected)
        self.db.commit()
        old_created_at = rejected.created_at

        response = self.client.post(
            f"/api/v1/requests/{request.public_id}/notify-donors",
            json={"donor_public_ids": [str(donor.public_id)]},
            headers=self._headers(requester_token),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["notified"], 1)
        self.db.refresh(rejected)
        self.assertEqual(rejected.status, "PENDING")
        self.assertGreater(rejected.created_at, old_created_at)

        self.assertEqual(
            self.client.patch(
                f"/api/v1/donor-requests/{rejected.public_id}/complete",
                headers=self._headers(donor_token),
            ).status_code,
            404,
        )

    def test_cooldown_boundary(self):
        donor, _ = self._create_donor()
        requester, _ = self._create_requester()
        request = self._create_request(requester.id, hospital="H1")
        midnight = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        self.db.add(
            DonationRecord(
                donor_id=donor.id,
                blood_request_id=request.id,
                hospital="H1",
                blood_type="O+",
                completed_at=midnight - timedelta(days=120),
            )
        )
        self.db.commit()
        self.assertEqual(find_matching_requests_for_donor(self.db, donor), [request])
        self.db.add(
            DonationRecord(
                donor_id=donor.id,
                blood_request_id=request.id,
                hospital="H1",
                blood_type="O+",
                completed_at=midnight - timedelta(days=119),
            )
        )
        self.db.commit()
        self.assertEqual(find_matching_requests_for_donor(self.db, donor), [])


if __name__ == "__main__":
    unittest.main()
