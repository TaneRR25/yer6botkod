import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request

import app.models  # noqa: F401
from app.api import auth
from app.auth.passwords import hash_password, verify_password
from app.database.session import Base
from app.models import AccountStatus, Role, User
from app.schemas import EmailPasswordRequest, WebRegistrationRequest, WebVerificationRequest
from app.database import session as database


class EmailAuthTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.db = self.Session()
        self.settings = SimpleNamespace(
            jwt_secret="test-jwt-secret-that-is-long-enough",
            jwt_expire_minutes=60,
            smtp_configured=True,
            founder_email="owner@example.com",
            founder_telegram_id=None,
            verification_ttl_minutes=5,
            verification_max_attempts=5,
            verification_resend_seconds=60,
        )
        self.request = Request({
            "type": "http", "method": "POST", "path": "/api/auth/login",
            "headers": [(b"user-agent", b"test-client")],
            "client": ("127.0.0.1", 1234), "server": ("test", 80),
            "scheme": "http", "query_string": b"",
        })

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_password_hash_is_not_plaintext_and_rejects_wrong_password(self):
        encoded = hash_password("a-test-password")
        self.assertNotEqual(encoded, "a-test-password")
        self.assertTrue(verify_password("a-test-password", encoded))
        self.assertFalse(verify_password("wrong-password", encoded))
        self.assertFalse(verify_password("anything", None))

    def test_login_creates_session_and_rejects_invalid_password(self):
        user = User(
            telegram_id=-1, telegram_display_name="Test", full_name="Test User",
            game_identifier="web-user", age=18, email="user@example.com",
            password_hash=hash_password("correct-password"),
            role=Role.USER, status=AccountStatus.ACTIVE, user_number="YB-000001",
        )
        self.db.add(user)
        self.db.commit()
        with patch.object(auth, "get_settings", return_value=self.settings):
            with patch("app.auth.tokens.get_settings", return_value=self.settings):
                result = auth.email_login(
                    EmailPasswordRequest(email="USER@example.com", password="correct-password"),
                    self.request, self.db,
                )
                self.assertEqual(result.user.email, "user@example.com")
                self.assertTrue(result.access_token)
                with self.assertRaises(HTTPException) as error:
                    auth.email_login(
                        EmailPasswordRequest(email="user@example.com", password="incorrect"),
                        self.request, self.db,
                    )
        self.assertEqual(error.exception.status_code, 401)

    def test_web_signup_requires_email_verification_then_logs_in(self):
        with patch.object(auth, "get_settings", return_value=self.settings):
            with patch("app.services.registration.get_settings", return_value=self.settings):
                with patch.object(auth, "send_verification_email", new_callable=AsyncMock) as send_email:
                    pending = asyncio.run(auth.web_register(
                        WebRegistrationRequest(
                            full_name="Owner Example", email="owner@example.com",
                            password="long-test-password", age=25, game_identifier="owner",
                        ),
                        self.db,
                    ))
                    self.assertTrue(pending["ok"])
                    code = send_email.await_args.args[1]
                with patch("app.auth.tokens.get_settings", return_value=self.settings):
                    authenticated = auth.verify_web_registration(
                        WebVerificationRequest(email="owner@example.com", code=code),
                        self.request, self.db,
                    )
        self.assertEqual(authenticated.user.role, Role.FOUNDER.value)
        self.assertIsNotNone(authenticated.user.email_verified_at)
        created = self.db.query(User).filter_by(email="owner@example.com").one()
        self.assertTrue(verify_password("long-test-password", created.password_hash))

    def test_signup_rejects_short_password(self):
        with patch.object(auth, "get_settings", return_value=SimpleNamespace(smtp_configured=True)):
            with self.assertRaises(HTTPException) as error:
                asyncio.run(auth.web_register(
                    WebRegistrationRequest(
                        full_name="Example User", email="new@example.com",
                        password="short-pass", age=20, game_identifier="new",
                    ),
                    self.db,
                ))
        self.assertEqual(error.exception.status_code, 422)

    def test_signup_requires_smtp(self):
        with patch.object(auth, "get_settings", return_value=SimpleNamespace(smtp_configured=False)):
            with self.assertRaises(HTTPException) as error:
                asyncio.run(auth.web_register(
                    WebRegistrationRequest(
                        full_name="Example User", email="new@example.com",
                        password="long-enough-password", age=20, game_identifier="new",
                    ),
                    self.db,
                ))
        self.assertEqual(error.exception.status_code, 503)

    def test_existing_database_gets_password_columns_without_data_loss(self):
        legacy = create_engine("sqlite://")
        try:
            with legacy.begin() as connection:
                connection.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY)"))
                connection.execute(text("CREATE TABLE registration_drafts (id INTEGER PRIMARY KEY)"))
            with patch.object(database, "engine", legacy):
                database._ensure_compatible_columns()
            self.assertIn("password_hash", {c["name"] for c in inspect(legacy).get_columns("users")})
            self.assertIn("password_hash", {c["name"] for c in inspect(legacy).get_columns("registration_drafts")})
        finally:
            legacy.dispose()

    def test_founder_account_is_seeded_idempotently_and_password_is_hashed(self):
        from app.database.session import Base

        Base.metadata.create_all(self.engine)
        settings = SimpleNamespace(
            founder_email="owner@example.com", founder_password="founder-seed-test-password",
            founder_login_configured=True, founder_telegram_id=54321,
        )
        with patch.object(database, "SessionLocal", self.Session), patch("app.config.get_settings", return_value=settings):
            database._seed_founder_account()
            database._seed_founder_account()
        founder = self.db.query(User).filter_by(email="owner@example.com").one()
        self.assertEqual(founder.telegram_id, 54321)
        self.assertEqual(founder.role, Role.FOUNDER)
        self.assertTrue(verify_password("founder-seed-test-password", founder.password_hash))
        self.assertEqual(self.db.query(User).filter_by(email="owner@example.com").count(), 1)
