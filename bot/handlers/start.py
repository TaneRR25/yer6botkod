from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message

from app.database import SessionLocal
from app.models import User
from bot.keyboards import existing_account_menu, start_menu

router = Router()


def _find_user(telegram_id: int) -> User | None:
    with SessionLocal() as db:
        user = db.query(User).filter_by(telegram_id=telegram_id).first()
        if user:
            db.expunge(user)
        return user


@router.message(CommandStart())
async def start(message: Message) -> None:
    if not message.from_user:
        return
    user = _find_user(message.from_user.id)
    if user:
        await message.answer(
            f"<b>Merhabalar, {user.full_name}.</b>\n\n"
            "Hesabınız başarıyla tanındı. Kişisel kullanıcı panelinize aşağıdaki butondan erişebilirsiniz.",
            reply_markup=existing_account_menu(),
        )
        return
    await message.answer(
        "<b>YER6BOT | KULLANICI PLATFORMU</b>\n\n"
        "Merhabalar, Yer6Bot sistemine hoş geldiniz.\n\n"
        "Platformumuza kayıt oluşturarak kişisel hesabınızı oluşturabilir, kullanıcı panelinize erişebilir ve "
        "sunulan hizmetlerden yararlanabilirsiniz.\n\n"
        "Kayıt işlemini tamamlamak için aşağıdaki butonu kullanabilirsiniz.",
        reply_markup=start_menu(),
    )


@router.callback_query(F.data == "about")
async def about(callback: CallbackQuery) -> None:
    await callback.answer()
    await callback.message.answer(
        "<b>Yer6Bot Hakkında</b>\n\n"
        "Yer6 topluluğu için güvenli hesap yönetimi, bildirim ve destek altyapısı sunan kullanıcı platformudur."
    )


@router.callback_query(F.data == "support")
async def support(callback: CallbackQuery) -> None:
    await callback.answer()
    await callback.message.answer(
        "<b>Destek Merkezi</b>\n\n"
        "Destek taleplerinizi görmek için /destek komutunu kullanın. "
        "Yeni talep açmak veya tüm konuşmayı görüntülemek için kullanıcı panelindeki Destek bölümünü ziyaret edin."
    )


@router.callback_query(F.data == "account:info")
async def account_info(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user:
        return
    user = _find_user(callback.from_user.id)
    if not user:
        await callback.message.answer("Hesap bulunamadı. /start ile yeniden deneyin.")
        return
    await callback.message.answer(
        "<b>HESAP BİLGİLERİ</b>\n\n"
        f"Kullanıcı no: <code>{user.user_number}</code>\n"
        f"Ad soyad: {user.full_name}\n"
        f"Oyun içi ID: {user.game_identifier}\n"
        f"E-posta: {user.email}\n"
        f"Rol: {user.role.value}\n"
        f"Durum: {user.status.value}"
    )
