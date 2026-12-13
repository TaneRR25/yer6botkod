from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from aiogram.exceptions import TelegramAPIError

from app.database import SessionLocal
from app.models import Notification, SupportMessage, SupportTicket, User
from app.permissions import has_permission

router = Router()


class SupportReply(StatesGroup):
    waiting = State()


def _support_user(telegram_id: int) -> User | None:
    with SessionLocal() as db:
        user = db.query(User).filter_by(telegram_id=telegram_id).first()
        if user:
            db.expunge(user)
        return user


@router.message(Command("destek"))
async def support_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    if not message.from_user:
        return
    user = _support_user(message.from_user.id)
    if not user:
        await message.answer("Destek panelini kullanmak için önce /start ile hesabınızı oluşturun.")
        return
    with SessionLocal() as db:
        if has_permission(user.role, "support.view"):
            tickets = db.query(SupportTicket).filter(SupportTicket.status != "closed").order_by(
                SupportTicket.priority.desc(), SupportTicket.updated_at.desc()
            ).limit(10).all()
            if not tickets:
                await message.answer("Şu anda açık destek talebi bulunmuyor.")
                return
            buttons = [
                [InlineKeyboardButton(
                    text=f"{ticket.ticket_number} | {ticket.priority.upper()} | {ticket.subject[:35]}",
                    callback_data=f"support:{ticket.id}",
                )]
                for ticket in tickets
            ]
            await message.answer("Açık destek taleplerini seçin:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
        else:
            tickets = db.query(SupportTicket).filter_by(user_id=user.id).order_by(
                SupportTicket.updated_at.desc()
            ).limit(10).all()
            if not tickets:
                await message.answer("Henüz destek talebiniz bulunmuyor.")
                return
            lines = [f"{ticket.ticket_number} — {ticket.subject} — {ticket.status}" for ticket in tickets]
            await message.answer("Destek talepleriniz:\n\n" + "\n".join(lines))


@router.callback_query(F.data.startswith("support:"))
async def support_ticket(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    if not callback.from_user or not callback.message:
        return
    ticket_id = int(callback.data.split(":", 1)[1])
    user = _support_user(callback.from_user.id)
    if not user or not has_permission(user.role, "support.reply"):
        await callback.message.answer("Bu talebe Telegram üzerinden yanıt verme yetkiniz bulunmamaktadır.")
        return
    with SessionLocal() as db:
        ticket = db.get(SupportTicket, ticket_id)
        if not ticket:
            await callback.message.answer("Talep bulunamadı.")
            return
        owner = db.get(User, ticket.user_id)
        messages = db.query(SupportMessage).filter_by(ticket_id=ticket_id).order_by(
            SupportMessage.created_at.desc(), SupportMessage.id.desc()
        ).limit(5).all()
    await state.update_data(ticket_id=ticket_id)
    await state.set_state(SupportReply.waiting)
    summary = "\n".join(
        f"• {item.sender_name}: {item.body[:180]}" for item in reversed(messages)
    )
    await callback.message.answer(
        f"📩 {ticket.ticket_number}\n"
        f"Konu: {ticket.subject}\n"
        f"Kullanıcı: {owner.full_name if owner else 'Bilinmiyor'}\n"
        f"Durum: {ticket.status}\n"
        f"Öncelik: {ticket.priority}\n\n"
        f"Son mesajlar:\n{summary}\n\n"
        "Yanıtınızı bu sohbete yazın.",
    )


@router.message(SupportReply.waiting)
async def support_reply(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    ticket_id = int(data["ticket_id"])
    if not message.from_user or not message.text:
        await state.clear()
        return
    user = _support_user(message.from_user.id)
    if not user or not has_permission(user.role, "support.reply"):
        await state.clear()
        await message.answer("Destek yanıtı yetkiniz bulunmamaktadır.")
        return
    from datetime import datetime, timezone
    with SessionLocal() as db:
        ticket = db.get(SupportTicket, ticket_id)
        if not ticket:
            await state.clear()
            await message.answer("Talep bulunamadı.")
            return
        body = message.text.strip()
        db.add(SupportMessage(
            ticket_id=ticket.id, sender_id=user.id, sender_name=user.full_name,
            sender_role=user.role.value, body=body,
        ))
        ticket.status = "answered"
        if ticket.first_response_at is None:
            ticket.first_response_at = datetime.now(timezone.utc)
        owner = db.get(User, ticket.user_id)
        db.add(Notification(
            user_id=ticket.user_id,
            title=f"{ticket.ticket_number} destek talebine yanıt geldi",
            body=f"Yanıt: {body}",
            kind="support",
        ))
        db.commit()
        telegram_delivery_failed = False
        if owner and owner.telegram_id > 0:
            try:
                await message.bot.send_message(
                    owner.telegram_id,
                    f"📩 {ticket.ticket_number} numaralı destek talebinize Telegram üzerinden yanıt geldi.\n\n"
                    f"Talep: {ticket.subject}\nYanıt: {body}",
                )
            except TelegramAPIError:
                telegram_delivery_failed = True
    await state.clear()
    await message.answer(
        f"{ticket.ticket_number} numaralı talep için yanıtınız kaydedildi."
        + (" Site bildirimi kaydedildi; Telegram bildirimi gönderilemedi." if telegram_delivery_failed else
           " Kullanıcıya Telegram ve site bildirimi gönderildi." if owner and owner.telegram_id > 0 else
           " Kullanıcıya site bildirimi gönderildi; Telegram hesabı bağlı değil." if owner else "")
    )
