from __future__ import annotations

from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import User, UserSession


def create_access_token(db: Session, user: User, *, device_label: str | None, ip_address: str | None) -> str:
    settings = get_settings()
    if not settings.jwt_secret:
        raise RuntimeError("JWT_SECRET ayarlanmamış.")
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    token_id = token_urlsafe(24)
    db.add(UserSession(
        user_id=user.id,
        token_id=token_id,
        device_label=device_label,
        ip_address=ip_address,
        expires_at=expires_at,
    ))
    return jwt.encode(
        {"sub": str(user.id), "jti": token_id, "exp": expires_at, "role": user.role.value},
        settings.jwt_secret,
        algorithm="HS256",
    )


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    if not settings.jwt_secret:
        raise JWTError("JWT yapılandırılmamış")
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
