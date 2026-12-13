import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.database.session import Base
from app.services.registration import (
    DuplicateEmailError,
    create_or_replace_draft,
    finalize_registration,
    verify_registration_code,
)


class RegistrationServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)

    def tearDown(self):
        self.engine.dispose()

    def test_code_verification_creates_numbered_user(self):
        with self.Session() as db:
            draft, code = create_or_replace_draft(
                db,
                telegram_id=10001,
                telegram_username="ornek",
                telegram_display_name="Örnek Kullanıcı",
                full_name="Örnek Kullanıcı",
                game_identifier="yer6-10001",
                age=19,
                email="ornek@example.com",
            )
            approved = verify_registration_code(db, 10001, code)
            user = finalize_registration(db, approved)
            self.assertEqual(user.user_number, "YB-000001")
            self.assertIsNotNone(user.email_verified_at)

    def test_email_cannot_be_reused(self):
        with self.Session() as db:
            create_or_replace_draft(
                db, telegram_id=10001, telegram_username=None, telegram_display_name="A",
                full_name="Örnek Kullanıcı", game_identifier="a", age=19, email="same@example.com",
            )
            with self.assertRaises(DuplicateEmailError):
                create_or_replace_draft(
                    db, telegram_id=10002, telegram_username=None, telegram_display_name="B",
                    full_name="İkinci Kullanıcı", game_identifier="b", age=20, email="same@example.com",
                )
