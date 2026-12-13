from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from email_validator import EmailNotValidError, validate_email

from app.database import SessionLocal
from app.email import EmailDeliveryError, send_verification_email
from app.services import (
    DuplicateEmailError, RegistrationError, create_or_replace_draft,
    finalize_registration, resend_verification_code, verify_registration_code,
)
from bot.keyboards import confirmation_menu, existing_account_menu, verify_menu

router = Router()


class Registration(StatesGroup):
    full_name = State()
    game_identifier = State()
    age = State()
    email = State()
    confirm = State()
    verify = State()


async def ask_full_name(target: Message, state: FSMContext) -> None:
    await state.set_state(Registration.full_name)
    await target.answer("<b>ADIM 1 – AD SOYAD</b>\n\nÖncelikle adınızı ve soyadınızı eksiksiz şekilde girmenizi rica ederiz.")


@router.callback_query(F.data == "register:start")
async def register_start(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await ask_full_name(callback.message, state)


@router.message(Registration.full_name)
async def full_name(message: Message, state: FSMContext) -> None:
    value = (message.text or "").strip()
    if len(value.split()) < 2 or len(value) > 150:
        await message.answer("Lütfen adınızı ve soyadınızı eksiksiz yazın.")
        return
    await state.update_data(full_name=value)
    await state.set_state(Registration.game_identifier)
    await message.answer("<b>ADIM 2 – OYUN İÇİ KULLANICI BİLGİSİ</b>\n\nLütfen oyun içinde kullandığınız kullanıcı ID numarasını veya oyuncu adınızı giriniz.")


@router.message(Registration.game_identifier)
async def game_identifier(message: Message, state: FSMContext) -> None:
    value = (message.text or "").strip()
    if not 2 <= len(value) <= 100:
        await message.answer("Oyun içi bilgi 2–100 karakter arasında olmalıdır.")
        return
    await state.update_data(game_identifier=value)
    await state.set_state(Registration.age)
    await message.answer("<b>ADIM 3 – YAŞ BİLGİSİ</b>\n\nYaşınız kaç? Lütfen yaşınızı rakam kullanarak belirtiniz. Örnek: <code>19</code>")


@router.message(Registration.age)
async def age(message: Message, state: FSMContext) -> None:
    try:
        value = int((message.text or "").strip())
    except ValueError:
        await message.answer("Yaş bilgisini yalnızca rakam kullanarak girin.")
        return
    if not 13 <= value <= 120:
        await message.answer("Yaş bilgisi 13 ile 120 arasında olmalıdır.")
        return
    await state.update_data(age=value)
    await state.set_state(Registration.email)
    await message.answer("<b>ADIM 4 – E-POSTA ADRESİ</b>\n\nLütfen aktif kullandığınız e-posta adresinizi giriniz. Hesap doğrulama ve önemli sistem bildirimleri bu adres üzerinden yapılır.")


@router.message(Registration.email)
async def email(message: Message, state: FSMContext) -> None:
    try:
        address = validate_email((message.text or "").strip(), check_deliverability=False).normalized
    except EmailNotValidError:
        await message.answer("Geçerli bir e-posta adresi girin.")
        return
    await state.update_data(email=address)
    data = await state.get_data()
    username = f"@{message.from_user.username}" if message.from_user and message.from_user.username else "—"
    await state.set_state(Registration.confirm)
    await message.answer(
        "<b>ADIM 5 – KAYIT BİLGİLERİNİ ONAYLAMA</b>\n\n"
        f"<b>Ad Soyad:</b> {data['full_name']}\n"
        f"<b>Oyun İçi ID:</b> {data['game_identifier']}\n"
        f"<b>Yaş:</b> {data['age']}\n"
        f"<b>E-posta:</b> {address}\n"
        f"<b>Telegram:</b> {username}\n"
        f"<b>Telegram ID:</b> <code>{message.from_user.id}</code>\n\n"
        "Bilgilerinizi kontrol edip onaylayın.", reply_markup=confirmation_menu()
    )


@router.callback_query(Registration.confirm, F.data == "register:edit")
async def edit_registration(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await ask_full_name(callback.message, state)


@router.callback_query(F.data == "register:cancel")
async def cancel_registration(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer("Kayıt işlemi iptal edildi.")
    await callback.message.answer("Kayıt işlemi iptal edildi. İstediğiniz zaman /start ile yeniden başlayabilirsiniz.")


@router.callback_query(Registration.confirm, F.data == "register:confirm")
async def confirm_registration(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    if not callback.from_user:
        return
    data = await state.get_data()
    try:
        with SessionLocal() as db:
            draft, code = create_or_replace_draft(
                db, telegram_id=callback.from_user.id, telegram_username=callback.from_user.username,
                telegram_display_name=callback.from_user.full_name, **data,
            )
        await send_verification_email(draft.email, code)
    except (DuplicateEmailError, RegistrationError) as error:
        await callback.message.answer(str(error))
        return
    except EmailDeliveryError as error:
        await callback.message.answer(f"{error} SMTP ayarlarını yöneticiye bildirin; kayıt bilgileri korunmuştur.")
        return
    await state.set_state(Registration.verify)
    await callback.message.answer(
        "<b>E-POSTA DOĞRULAMA</b>\n\nE-posta adresinize 6 haneli bir doğrulama kodu gönderdik. "
        "Kod 5 dakika geçerlidir. Lütfen kodu bu sohbete yazın.", reply_markup=verify_menu()
    )


@router.message(Registration.verify)
async def verify_code(message: Message, state: FSMContext) -> None:
    code = (message.text or "").strip()
    if not (code.isdigit() and len(code) == 6):
        await message.answer("Lütfen e-postanıza gelen 6 haneli kodu girin.", reply_markup=verify_menu())
        return
    try:
        with SessionLocal() as db:
            draft = verify_registration_code(db, message.from_user.id, code)
            user = finalize_registration(db, draft)
    except RegistrationError as error:
        await message.answer(str(error), reply_markup=verify_menu())
        return
    await state.clear()
    await message.answer(
        "<b>YER6BOT | KAYIT BAŞARILI</b>\n\n"
        f"Merhabalar, {user.full_name}. Hesabınız başarıyla oluşturulmuştur.\n\n"
        f"Kullanıcı numaranız: <code>{user.user_number}</code>\n\n"
        "Artık kişisel kullanıcı panelinize erişebilirsiniz.", reply_markup=existing_account_menu()
    )


@router.callback_query(Registration.verify, F.data == "register:resend")
async def resend_code(callback: CallbackQuery) -> None:
    await callback.answer()
    if not callback.from_user:
        return
    try:
        with SessionLocal() as db:
            draft, code = resend_verification_code(db, callback.from_user.id)
        await send_verification_email(draft.email, code)
    except (RegistrationError, EmailDeliveryError) as error:
        await callback.message.answer(str(error))
        return
    await callback.message.answer("Yeni doğrulama kodu e-posta adresinize gönderildi.", reply_markup=verify_menu())
