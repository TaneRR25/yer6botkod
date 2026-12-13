import unittest
from unittest.mock import Mock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi import HTTPException

import app.models  # noqa: F401
from app.api import support
from app.database.session import Base
from app.models import AccountStatus, Role, User


class SupportTicketTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        with self.Session() as db:
            self.customer = User(
                telegram_id=10001, telegram_display_name="Kullanıcı", full_name="Örnek Kullanıcı",
                game_identifier="oyuncu-1", age=20, email="user@example.com", role=Role.USER,
                status=AccountStatus.ACTIVE, user_number="YB-000001",
            )
            self.support_agent = User(
                telegram_id=10002, telegram_display_name="Destek", full_name="Destek Yetkilisi",
                game_identifier="support-1", age=25, email="support@example.com", role=Role.SUPPORT,
                status=AccountStatus.ACTIVE, user_number="YB-000002",
            )
            db.add_all([self.customer, self.support_agent])
            db.commit()
            db.refresh(self.customer)
            db.refresh(self.support_agent)
            self.customer_id = self.customer.id
            self.agent_id = self.support_agent.id

    def tearDown(self):
        self.engine.dispose()

    def test_support_reply_is_saved_and_ticket_numbered_even_without_bot_token(self):
        original_get_settings = support.get_settings
        support.get_settings = lambda: type("Settings", (), {"bot_token": ""})()
        try:
            with self.Session() as db:
                customer = db.get(User, self.customer_id)
                agent = db.get(User, self.agent_id)
                ticket = support.create_ticket(
                    support.TicketCreate(subject="Giriş sorunu", message="Hesabıma giremiyorum."),
                    customer, db,
                )
                self.assertEqual(ticket["ticket_number"], "TKT-000001")
                reply = support.add_message(
                    ticket["id"], support.MessageCreate(message="Talebinizi inceliyoruz."),
                    agent, db,
                )
                self.assertFalse(reply["telegram_notified"])
                self.assertIn("BOT_TOKEN", reply["telegram_notice"])
                thread = support.get_ticket(ticket["id"], customer, db)
                self.assertEqual(len(thread["messages"]), 2)
                self.assertEqual(thread["status"], "answered")
                self.assertEqual(thread["messages"][1]["body"], "Talebinizi inceliyoruz.")
        finally:
            support.get_settings = original_get_settings

    def test_user_cannot_read_another_users_ticket(self):
        with self.Session() as db:
            customer = db.get(User, self.customer_id)
            other_customer = User(
                telegram_id=10003, telegram_display_name="Başka", full_name="Başka Kullanıcı",
                game_identifier="oyuncu-2", age=21, email="other@example.com", role=Role.USER,
                status=AccountStatus.ACTIVE, user_number="YB-000003",
            )
            db.add(other_customer)
            db.commit()
            ticket = support.create_ticket(
                support.TicketCreate(subject="Destek isteği", message="Yardım gerekiyor."),
                customer, db,
            )
            with self.assertRaises(HTTPException) as context:
                support.get_ticket(ticket["id"], other_customer, db)
            self.assertEqual(getattr(context.exception, "status_code", None), 404)

    def test_support_reply_sends_ticket_number_and_reply_to_telegram(self):
        response = Mock()
        response.json.return_value = {"ok": True}
        with patch.object(support, "get_settings", return_value=type("Settings", (), {"bot_token": "bot-token"})()):
            with patch.object(support.httpx, "post", return_value=response) as send_message:
                with self.Session() as db:
                    customer = db.get(User, self.customer_id)
                    agent = db.get(User, self.agent_id)
                    ticket = support.create_ticket(
                        support.TicketCreate(subject="Hesap yardımı", message="Hesabımla ilgili sorum var."),
                        customer, db,
                    )
                    result = support.add_message(
                        ticket["id"], support.MessageCreate(message="Talebinizi aldık."),
                        agent, db,
                    )

        self.assertTrue(result["telegram_notified"])
        self.assertEqual(send_message.call_args.kwargs["json"]["chat_id"], 10001)
        self.assertIn("TKT-000001", send_message.call_args.kwargs["json"]["text"])
        self.assertIn("Talebinizi aldık.", send_message.call_args.kwargs["json"]["text"])
