from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.token import TokenValidationError

from app.config import get_settings
from app.database import init_db
from bot.handlers import admin_router, registration_router, start_router, support_router


async def main() -> None:
    settings = get_settings()
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN .env dosyasında ayarlanmalıdır.")
    if not settings.founder_telegram_id:
        logging.getLogger(__name__).warning(
            "FOUNDER_TELEGRAM_ID ayarlı değil; kurucu hesabını Telegram kimliğine bağlamak için .env dosyasında ayarlayın."
        )
    init_db()
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(start_router)
    dp.include_router(registration_router)
    dp.include_router(admin_router)
    dp.include_router(support_router)
    try:
        bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    except TokenValidationError as error:
        raise RuntimeError("BOT_TOKEN biçimi geçersiz. BotFather'dan tokeni yeniden kontrol edin.") from error
    try:
        await bot.get_me()
    except TelegramUnauthorizedError as error:
        await bot.session.close()
        raise RuntimeError("BOT_TOKEN Telegram tarafından reddedildi. BotFather tokenini .env dosyasında kontrol edin.") from error
    except TelegramNetworkError as error:
        await bot.session.close()
        raise RuntimeError("Telegram API'ye ulaşılamıyor. İnternet bağlantısını kontrol edip yeniden deneyin.") from error
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        asyncio.run(main())
    except RuntimeError as error:
        logging.getLogger(__name__).error("%s", error)
        raise SystemExit(1) from error
