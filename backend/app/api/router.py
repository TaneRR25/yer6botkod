from fastapi import APIRouter

from app.api import admin, auth, me, notifications, support

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router, prefix="/auth", tags=["Kimlik doğrulama"])
api_router.include_router(me.router, prefix="/me", tags=["Kullanıcı"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["Bildirimler"])
api_router.include_router(support.router, prefix="/support", tags=["Destek"])
api_router.include_router(admin.router, prefix="/admin", tags=["Yönetim"])

