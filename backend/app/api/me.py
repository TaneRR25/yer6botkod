from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import User, UserSession
from app.schemas.api import ProfileUpdate, UserPublic
from app.services.audit import write_audit

router = APIRouter()


@router.get("", response_model=UserPublic)
def get_me(user: User = Depends(get_current_user)) -> User:
    return user


@router.get("/sessions")
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    sessions = db.query(UserSession).filter_by(user_id=user.id).order_by(UserSession.created_at.desc()).all()
    return [{
        "id": item.id, "device_label": item.device_label, "ip_address": item.ip_address,
        "created_at": item.created_at, "expires_at": item.expires_at, "revoked": bool(item.revoked_at),
    } for item in sessions]


@router.post("/sessions/revoke-all")
def revoke_other_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    now = datetime.now(timezone.utc)
    for item in db.query(UserSession).filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).all():
        item.revoked_at = now
    write_audit(db, "auth.sessions_revoked", actor_id=user.id, target_user_id=user.id, detail="Tüm oturumlar kapatıldı.")
    db.commit()
    return {"ok": True, "message": "Tüm oturumlar sonlandırıldı. Telegram üzerinden tekrar giriş yapın."}


@router.patch("/profile", response_model=UserPublic)
def update_profile(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserPublic:
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.game_identifier is not None:
        user.game_identifier = payload.game_identifier.strip()
    if payload.age is not None:
        user.age = payload.age
    write_audit(db, "profile.updated", actor_id=user.id, target_user_id=user.id, detail="Profil bilgileri güncellendi.")
    db.commit()
    db.refresh(user)
    return UserPublic.model_validate(user)
