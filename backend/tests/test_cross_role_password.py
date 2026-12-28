"""Tests for unique email+password credentials across donor and requester roles."""

import atexit
import os
import shutil
import sys
import tempfile
import unittest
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
    or tempfile.mkdtemp(prefix="blood_coord_auth_test_")
)
os.environ["BLOOD_COORD_TEST_TMP"] = str(_TMP_DIR)
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DIR / 'test.db'}"
os.environ["SECRET_KEY"] = "test-secret-key-at-least-32-bytes-long"
os.environ["REFRESH_SECRET_KEY"] = "test-refresh-secret-key-at-least-32-bytes"
os.environ["SMTP_HOST"] = ""
os.environ["SMTP_FROM_EMAIL"] = ""
# Never hit the live Upstash/Redis instance from tests: its counters persist
# across runs (5 attempts / 5 min) and cause flaky 429s on repeated local runs.
os.environ["UPSTASH_REDIS_REST_URL"] = ""
os.environ["UPSTASH_REDIS_REST_TOKEN"] = ""
os.environ["REDIS_URL"] = ""

import app.main as main_module  # noqa: E402
import app.rate_limit as rate_limit  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.models.verification_code import VerificationCode  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

rate_limit.RATE_LIMIT_FILE = _TMP_DIR / "test_cross_role_password_rate_limit.json"
rate_limit._data = {}


def _cleanup_test_files():
    engine.dispose()
    shutil.rmtree(_TMP_DIR, ignore_errors=True)


atexit.register(_cleanup_test_files)


def donor_payload(email: str, password: str) -> dict:
    return {
        "name": "Test Donor",
        "age": 25,
        "gender": "female",
        "blood_group": "O+",
        "email": email,
        "address": "Main St",
        "password": password,
        "confirm_password": password,
    }


def requester_payload(email: str, password: str) -> dict:
    return {
        "name": "Test Requester",
        "email": email,
        "address": "Main St",
        "password": password,
        "confirm_password": password,
    }


class CrossRolePasswordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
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
        # OTP rate limiting is keyed by email and shared across roles;
        # disable it here so these tests focus purely on credential rules.
        for module in (
            "app.api.v1.endpoints.auth",
            "app.api.v1.endpoints.requester_auth",
        ):
            patcher = patch(f"{module}.check_rate_limit")
            patcher.start()
            self.addCleanup(patcher.stop)
        self.db = SessionLocal()
        self.client = TestClient(main_module.app, raise_server_exceptions=False)

    def tearDown(self):
        self.db.close()

    def _latest_code(self, email: str, purpose: str, role: str) -> str:
        entry = (
            self.db.query(VerificationCode)
            .filter(
                VerificationCode.email == email,
                VerificationCode.purpose == purpose,
                VerificationCode.role == role,
            )
            .order_by(VerificationCode.created_at.desc())
            .first()
        )
        self.assertIsNotNone(entry)
        return entry.code

    def _verify_email(self, role: str, email: str) -> None:
        code = self._latest_code(email, "signup", role)
        path = "/api/v1/auth/verify-email" if role == "donor" else "/api/v1/requester-auth/verify-email"
        res = self.client.post(path, json={"email": email, "code": code})
        self.assertEqual(res.status_code, 200, res.text)

    def test_requester_signup_with_donor_password_rejected(self):
        res = self.client.post(
            "/api/v1/auth/signup", json=donor_payload("shared1@gmail.com", "Strong1!")
        )
        self.assertEqual(res.status_code, 201, res.text)

        res = self.client.post(
            "/api/v1/requester-auth/signup",
            json=requester_payload("shared1@gmail.com", "Strong1!"),
        )
        self.assertEqual(res.status_code, 400, res.text)
        self.assertEqual(res.json()["detail"], "Please choose a different password.")

    def test_donor_signup_with_requester_password_rejected(self):
        res = self.client.post(
            "/api/v1/requester-auth/signup",
            json=requester_payload("shared2@gmail.com", "Strong1!"),
        )
        self.assertEqual(res.status_code, 201, res.text)

        res = self.client.post(
            "/api/v1/auth/signup", json=donor_payload("shared2@gmail.com", "Strong1!")
        )
        self.assertEqual(res.status_code, 400, res.text)
        self.assertEqual(res.json()["detail"], "Please choose a different password.")

    def test_same_email_different_password_allowed(self):
        res = self.client.post(
            "/api/v1/auth/signup", json=donor_payload("shared3@gmail.com", "Strong1!")
        )
        self.assertEqual(res.status_code, 201, res.text)

        res = self.client.post(
            "/api/v1/requester-auth/signup",
            json=requester_payload("shared3@gmail.com", "Strong2@"),
        )
        self.assertEqual(res.status_code, 201, res.text)

        self._verify_email("donor", "shared3@gmail.com")
        self._verify_email("requester", "shared3@gmail.com")

        donor_login = self.client.post(
            "/api/v1/auth/login",
            data={"username": "shared3@gmail.com", "password": "Strong1!"},
        )
        requester_login = self.client.post(
            "/api/v1/requester-auth/login",
            data={"username": "shared3@gmail.com", "password": "Strong2@"},
        )
        self.assertEqual(donor_login.status_code, 200, donor_login.text)
        self.assertEqual(requester_login.status_code, 200, requester_login.text)

    def test_password_reset_cannot_match_other_role_password(self):
        self.assertEqual(
            self.client.post(
                "/api/v1/auth/signup",
                json=donor_payload("shared4@gmail.com", "Strong1!"),
            ).status_code,
            201,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/requester-auth/signup",
                json=requester_payload("shared4@gmail.com", "Strong2@"),
            ).status_code,
            201,
        )

        self.assertEqual(
            self.client.post(
                "/api/v1/requester-auth/forgot-password",
                json={"email": "shared4@gmail.com"},
            ).status_code,
            200,
        )
        code = self._latest_code("shared4@gmail.com", "reset", "requester")

        res = self.client.post(
            "/api/v1/requester-auth/reset-password",
            json={
                "email": "shared4@gmail.com",
                "code": code,
                "new_password": "Strong1!",
            },
        )
        self.assertEqual(res.status_code, 400, res.text)
        self.assertEqual(res.json()["detail"], "Please choose a different password.")

        res = self.client.post(
            "/api/v1/requester-auth/reset-password",
            json={
                "email": "shared4@gmail.com",
                "code": code,
                "new_password": "Strong3#",
            },
        )
        self.assertEqual(res.status_code, 200, res.text)
        self._verify_email("requester", "shared4@gmail.com")
        self.assertEqual(
            self.client.post(
                "/api/v1/requester-auth/login",
                data={"username": "shared4@gmail.com", "password": "Strong3#"},
            ).status_code,
            200,
        )

    def test_forgot_password_from_other_role_endpoint_sends_code(self):
        self.assertEqual(
            self.client.post(
                "/api/v1/requester-auth/signup",
                json=requester_payload("cross1@gmail.com", "Strong1!"),
            ).status_code,
            201,
        )
        self._verify_email("requester", "cross1@gmail.com")

        # User opened the donor forgot-password page by mistake.
        res = self.client.post(
            "/api/v1/auth/forgot-password", json={"email": "cross1@gmail.com"}
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            res.json()["message"],
            "If an account exists for this email, a verification code has been sent.",
        )
        code = self._latest_code("cross1@gmail.com", "reset", "requester")

        self.assertEqual(
            self.client.post(
                "/api/v1/auth/verify-reset-code",
                json={"email": "cross1@gmail.com", "code": code},
            ).status_code,
            200,
        )
        res = self.client.post(
            "/api/v1/auth/reset-password",
            json={
                "email": "cross1@gmail.com",
                "code": code,
                "new_password": "Strong2@",
            },
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            self.client.post(
                "/api/v1/requester-auth/login",
                data={"username": "cross1@gmail.com", "password": "Strong2@"},
            ).status_code,
            200,
        )

    def test_forgot_password_unknown_email_not_revealed(self):
        for path in ("/api/v1/auth/forgot-password", "/api/v1/requester-auth/forgot-password"):
            res = self.client.post(path, json={"email": "nobody@gmail.com"})
            self.assertEqual(res.status_code, 200, res.text)
            self.assertEqual(
                res.json()["message"],
                "If an account exists for this email, a verification code has been sent.",
            )
            self.assertNotIn("No account", res.text)
        self.assertEqual(
            self.db.query(VerificationCode)
            .filter(VerificationCode.email == "nobody@gmail.com")
            .count(),
            0,
        )

    def test_dual_role_reset_updates_only_selected_role(self):
        self.assertEqual(
            self.client.post(
                "/api/v1/auth/signup",
                json=donor_payload("cross2@gmail.com", "Strong1!"),
            ).status_code,
            201,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/requester-auth/signup",
                json=requester_payload("cross2@gmail.com", "Strong2@"),
            ).status_code,
            201,
        )
        self._verify_email("donor", "cross2@gmail.com")
        self._verify_email("requester", "cross2@gmail.com")

        self.assertEqual(
            self.client.post(
                "/api/v1/requester-auth/forgot-password",
                json={"email": "cross2@gmail.com"},
            ).status_code,
            200,
        )
        code = self._latest_code("cross2@gmail.com", "reset", "requester")
        res = self.client.post(
            "/api/v1/requester-auth/reset-password",
            json={
                "email": "cross2@gmail.com",
                "code": code,
                "new_password": "Strong3#",
            },
        )
        self.assertEqual(res.status_code, 200, res.text)

        self.assertEqual(
            self.client.post(
                "/api/v1/auth/login",
                data={"username": "cross2@gmail.com", "password": "Strong1!"},
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/requester-auth/login",
                data={"username": "cross2@gmail.com", "password": "Strong3#"},
            ).status_code,
            200,
        )


class EmailRateLimitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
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
        rate_limit.RATE_LIMIT_FILE = _TMP_DIR / "rate_limit.json"
        rate_limit.RATE_LIMIT_FILE.unlink(missing_ok=True)
        rate_limit._data = {}
        rate_limit._dirty = False
        # Use the file-backed store so tests do not touch a live Redis/Upstash instance.
        for target in ("_check_redis", "_reset_redis"):
            patcher = patch.object(rate_limit, target, return_value=False)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.db = SessionLocal()
        self.client = TestClient(main_module.app, raise_server_exceptions=False)

    def tearDown(self):
        self.db.close()

    def _create_verified_donor(self, email: str, password: str = "Strong1!") -> None:
        res = self.client.post("/api/v1/auth/signup", json=donor_payload(email, password))
        self.assertEqual(res.status_code, 201, res.text)
        code = (
            self.db.query(VerificationCode)
            .filter(
                VerificationCode.email == email,
                VerificationCode.purpose == "signup",
                VerificationCode.role == "donor",
            )
            .order_by(VerificationCode.created_at.desc())
            .first()
            .code
        )
        res = self.client.post("/api/v1/auth/verify-email", json={"email": email, "code": code})
        self.assertEqual(res.status_code, 200, res.text)

    @staticmethod
    def _rotating_ip(attempt: int) -> dict[str, str]:
        return {"X-Forwarded-For": f"10.0.{attempt}.{attempt + 1}"}

    def test_login_limit_follows_email_not_ip(self):
        self._create_verified_donor("rl1@gmail.com")
        self._create_verified_donor("rl_other@gmail.com")

        for attempt in range(5):
            res = self.client.post(
                "/api/v1/auth/login",
                data={"username": "rl1@gmail.com", "password": "Wrong1!"},
                headers=self._rotating_ip(attempt),
            )
            self.assertEqual(res.status_code, 401, res.text)

        res = self.client.post(
            "/api/v1/auth/login",
            data={"username": "rl1@gmail.com", "password": "Strong1!"},
            headers=self._rotating_ip(99),
        )
        self.assertEqual(res.status_code, 429, res.text)

        # A different email from the exact same IP is unaffected.
        res = self.client.post(
            "/api/v1/auth/login",
            data={"username": "rl_other@gmail.com", "password": "Wrong1!"},
            headers=self._rotating_ip(99),
        )
        self.assertEqual(res.status_code, 401, res.text)

        # Successful login clears the email's counter.
        res = self.client.post(
            "/api/v1/auth/login",
            data={"username": "rl_other@gmail.com", "password": "Strong1!"},
            headers=self._rotating_ip(100),
        )
        self.assertEqual(res.status_code, 200, res.text)
        for attempt in range(5):
            res = self.client.post(
                "/api/v1/auth/login",
                data={"username": "rl_other@gmail.com", "password": "Wrong1!"},
                headers=self._rotating_ip(200 + attempt),
            )
            self.assertEqual(res.status_code, 401, res.text)
        res = self.client.post(
            "/api/v1/auth/login",
            data={"username": "rl_other@gmail.com", "password": "Wrong1!"},
            headers=self._rotating_ip(299),
        )
        self.assertEqual(res.status_code, 429, res.text)

    def test_otp_limit_follows_email_not_ip(self):
        self._create_verified_donor("rl2@gmail.com")
        self._create_verified_donor("rl3@gmail.com")
        rate_limit._data = {}

        for attempt in range(5):
            res = self.client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "rl2@gmail.com"},
                headers=self._rotating_ip(attempt),
            )
            self.assertEqual(res.status_code, 200, res.text)

        res = self.client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "rl2@gmail.com"},
            headers=self._rotating_ip(99),
        )
        self.assertEqual(res.status_code, 429, res.text)

        res = self.client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "rl3@gmail.com"},
            headers=self._rotating_ip(99),
        )
        self.assertEqual(res.status_code, 200, res.text)

    def test_login_limit_shared_across_roles_for_same_email(self):
        self._create_verified_donor("rl4@gmail.com")
        for attempt in range(5):
            res = self.client.post(
                "/api/v1/requester-auth/login",
                data={"username": "rl4@gmail.com", "password": "Wrong1!"},
                headers=self._rotating_ip(attempt),
            )
            self.assertEqual(res.status_code, 401, res.text)

        res = self.client.post(
            "/api/v1/auth/login",
            data={"username": "rl4@gmail.com", "password": "Strong1!"},
            headers=self._rotating_ip(99),
        )
        self.assertEqual(res.status_code, 429, res.text)


if __name__ == "__main__":
    unittest.main()
