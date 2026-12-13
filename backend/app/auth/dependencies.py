from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.auth.tokens import decode_access_token
from app.database import get_db
from app.models import AccountStatus, User, UserSession
from app.permissions import has_permission

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Oturum gerekli.")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id, token_id = int(payload["sub"]), payload["jti"]
    except (JWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Geçersiz veya süresi dolmuş oturum.")
    session = db.query(UserSession).filter_by(token_id=token_id, user_id=user_id).first()
    if not session:
        raise HTTPException(status_code=401, detail="Oturum geçersiz kılınmış.")
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if session.revoked_at or expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Oturum geçersiz kılınmış.")
    user = db.get(User, user_id)
    if not user or user.status != AccountStatus.ACTIVE:
        raise HTTPException(status_code=403, detail="Hesabın erişimi kısıtlanmış.")
    return user


def require_permission(permission: str) -> Callable:
    def check(user: User = Depends(get_current_user)) -> User:
        if not has_permission(user.role, permission):
            raise HTTPException(status_code=403, detail="Bu işlem için yetkiniz bulunmamaktadır.")
        return user
    return check
