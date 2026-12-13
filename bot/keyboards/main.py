from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from app.config import get_settings


def _web_button(text: str, path: str = "") -> InlineKeyboardButton:
    base = get_settings().web_app_url.rstrip("/")
    return InlineKeyboardButton(text=text, web_app=WebAppInfo(url=f"{base}{path}"))


def start_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Hesap Oluştur", callback_data="register:start")],
        [_web_button("👤 Hesabıma Giriş Yap")],
        [InlineKeyboardButton(text="ℹ️ Platform Hakkında", callback_data="about")],
        [InlineKeyboardButton(text="📞 Destek", callback_data="support")],
    ])


def existing_account_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_web_button("🚀 Kullanıcı Panelini Aç")],
        [InlineKeyboardButton(text="👤 Hesap Bilgilerim", callback_data="account:info")],
        [InlineKeyboardButton(text="📞 Destek", callback_data="support")],
    ])


def confirmation_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Bilgileri Onayla", callback_data="register:confirm")],
        [InlineKeyboardButton(text="✏️ Bilgileri Düzenle", callback_data="register:edit")],
        [InlineKeyboardButton(text="❌ Kaydı İptal Et", callback_data="register:cancel")],
    ])


def verify_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔁 Yeni Kod Gönder", callback_data="register:resend")],
        [InlineKeyboardButton(text="❌ Kaydı İptal Et", callback_data="register:cancel")],
    ])


def admin_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_web_button("🖥 Yönetim Panelini Aç", "/#admin")],
        [InlineKeyboardButton(text="📊 Sistem İstatistikleri", callback_data="admin:stats")],
        [InlineKeyboardButton(text="👥 Kullanıcı Yönetimi", callback_data="admin:users")],
        [InlineKeyboardButton(text="📧 E-posta Yönetimi", callback_data="admin:email")],
    ])
