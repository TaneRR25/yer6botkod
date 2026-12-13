from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl


class TelegramAuthError(ValueError):
    pass


@dataclass(frozen=True)
class TelegramIdentity:
    telegram_id: int
    username: str | None
    display_name: str
    photo_url: str | None


def validate_init_data(init_data: str, bot_token: str, max_age_seconds: int) -> TelegramIdentity:
    """Validate Telegram WebApp initData exactly as prescribed by Telegram."""
    if not bot_token:
        raise TelegramAuthError("Sunucuda bot doğrulaması yapılandırılmamış.")
    params = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = params.pop("hash", None)
    auth_date = params.get("auth_date")
    raw_user = params.get("user")
    if not received_hash or not auth_date or not raw_user:
        raise TelegramAuthError("Geçersiz Telegram Mini App verisi.")
    try:
        if int(time.time()) - int(auth_date) > max_age_seconds:
            raise TelegramAuthError("Telegram oturum verisinin süresi dolmuş.")
    except ValueError as error:
        raise TelegramAuthError("Geçersiz Telegram zaman damgası.") from error

    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(params.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_hash, received_hash):
        raise TelegramAuthError("Telegram oturum imzası doğrulanamadı.")

    import json
    try:
        user = json.loads(raw_user)
        telegram_id = int(user["id"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise TelegramAuthError("Telegram kullanıcı bilgisi okunamadı.") from error
    display_name = " ".join(part for part in [user.get("first_name", ""), user.get("last_name", "")] if part).strip()
    return TelegramIdentity(
        telegram_id=telegram_id,
        username=user.get("username"),
        display_name=display_name or "Telegram Kullanıcısı",
        photo_url=user.get("photo_url"),
    )
