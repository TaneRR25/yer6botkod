from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app.database import SessionLocal
from app.models import User
from app.permissions import has_permission
from bot.keyboards import admin_menu

router = Router()


def _admin_for(telegram_id: int) -> User | None:
    with SessionLocal() as db:
        user = db.query(User).filter_by(telegram_id=telegram_id).first()
        if user:
            db.expunge(user)
        return user


def _may_admin(user: User | None) -> bool:
    return bool(user and has_permission(user.role, "dashboard.view"))


@router.message(Command("aadmin"))
async def admin(message: Message) -> None:
    if not message.from_user or not _may_admin(_admin_for(message.from_user.id)):
        await message.answer("Bu komutu kullanma yetkiniz bulunmamaktadır.")
        return
    await message.answer(
        "<b>YER6BOT | YÖNETİM MERKEZİ</b>\n\n"
        "Yönetim paneline hoş geldiniz. Sistem üzerinde gerçekleştirmek istediğiniz işlemi seçebilirsiniz.",
        reply_markup=admin_menu(),
    )


@router.callback_query(F.data.startswith("admin:"))
async def admin_shortcut(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user or not _may_admin(_admin_for(callback.from_user.id)):
        await callback.message.answer("Bu işlem için yetkiniz bulunmamaktadır.")
        return
    messages = {
        "admin:stats": "Yönetim panelindeki Sistem Özeti alanı canlı veritabanı istatistiklerini gösterir.",
        "admin:users": "Kullanıcı Yönetimi için Yönetim Panelini Aç butonunu kullanın.",
        "admin:email": "E-posta kayıtları yönetim panelinde yetkinize göre görüntülenir.",
    }
    await callback.message.answer(messages.get(callback.data, "Yönetim panelini açın."))
