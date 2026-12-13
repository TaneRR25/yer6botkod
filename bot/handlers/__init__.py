from bot.handlers.admin import router as admin_router
from bot.handlers.registration import router as registration_router
from bot.handlers.start import router as start_router
from bot.handlers.support import router as support_router

__all__ = ["admin_router", "registration_router", "start_router", "support_router"]
