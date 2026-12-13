from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.auth.telegram import TelegramAuthError, validate_init_data
from app.auth.tokens import create_access_token
from app.config import get_settings
from app.database import get_db
from app.models import AccountStatus, User
from app.schemas import AuthRequest, AuthResponse
from app.services.audit import write_audit

router = APIRouter()


@router.post("/telegram", response_model=AuthResponse)
def telegram_login(payload: AuthRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    settings = get_settings()
    try:
        identity = validate_init_data(payload.init_data, settings.bot_token, settings.telegram_auth_max_age_seconds)
    except TelegramAuthError as error:
        raise HTTPException(status_code=401, detail=str(error))
    user = db.query(User).filter_by(telegram_id=identity.telegram_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Kayıtlı hesap bulunamadı. Lütfen bot üzerinden kayıt olun.")
    if user.status != AccountStatus.ACTIVE:
        raise HTTPException(status_code=403, detail="Hesabınızın erişimi kısıtlanmıştır.")
    user.telegram_username = identity.username
    user.telegram_display_name = identity.display_name
    user.telegram_photo_url = identity.photo_url
    user.last_login_at = datetime.now(timezone.utc)
    token = create_access_token(
        db, user,
        device_label=request.headers.get("user-agent", "")[:200],
        ip_address=request.client.host if request.client else None,
    )
    write_audit(db, "auth.telegram_login", actor_id=user.id, target_user_id=user.id, detail="Telegram Mini App oturumu açıldı.")
    db.commit()
    db.refresh(user)
    return AuthResponse(access_token=token, user=user)
