from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import String, cast, func, or_
from sqlalchemy.orm import Session

from app.auth import require_permission
from app.database import get_db
from app.models import AccountStatus, AuditLog, Role, User
from app.permissions import has_permission
from app.schemas import AdminDashboard, UserListItem, UserStatusUpdate
from app.services.audit import write_audit

router = APIRouter()
ADMIN_ROLES = (Role.FOUNDER, Role.SUPER_ADMIN, Role.ADMIN, Role.MODERATOR, Role.SUPPORT, Role.EMAIL_MANAGER, Role.ANALYST)


def _utc_cutoff(days: int = 0) -> datetime:
    now = datetime.now(timezone.utc)
    return (now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days))


def _item(user: User) -> UserListItem:
    return UserListItem(
        id=user.id, user_number=user.user_number, full_name=user.full_name,
        telegram_username=user.telegram_username, email=user.email,
        role=user.role.value, status=user.status.value, created_at=user.created_at,
    )


@router.get("/dashboard", response_model=AdminDashboard)
def dashboard(
    _: User = Depends(require_permission("dashboard.view")), db: Session = Depends(get_db)
) -> AdminDashboard:
    today = _utc_cutoff()
    week = today - timedelta(days=6)
    month = today - timedelta(days=29)
    online = datetime.now(timezone.utc) - timedelta(minutes=10)
    users = db.query(User)
    recent = users.order_by(User.created_at.desc()).limit(8).all()
    return AdminDashboard(
        total_users=users.count(),
        active_users=users.filter(User.status == AccountStatus.ACTIVE).count(),
        registered_today=users.filter(User.created_at >= today).count(),
        registered_week=users.filter(User.created_at >= week).count(),
        registered_month=users.filter(User.created_at >= month).count(),
        online_users=users.filter(User.last_login_at >= online, User.status == AccountStatus.ACTIVE).count(),
        verified_emails=users.filter(User.email_verified_at.is_not(None)).count(),
        unverified_emails=users.filter(User.email_verified_at.is_(None)).count(),
        blocked_users=users.filter(User.status == AccountStatus.BLOCKED).count(),
        admin_count=users.filter(User.role.in_(ADMIN_ROLES)).count(),
        recent_registrations=[_item(user) for user in recent],
    )


@router.get("/users", response_model=list[UserListItem])
def list_users(
    q: str = Query(default="", max_length=100),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    _: User = Depends(require_permission("users.view")), db: Session = Depends(get_db),
) -> list[UserListItem]:
    statement = db.query(User)
    if q.strip():
        term = f"%{q.strip()}%"
        statement = statement.filter(or_(
            User.full_name.ilike(term), User.email.ilike(term), User.user_number.ilike(term),
            User.telegram_username.ilike(term), cast(User.telegram_id, String).ilike(term),
        ))
    return [_item(user) for user in statement.order_by(User.created_at.desc()).offset(offset).limit(limit).all()]


@router.patch("/users/{user_id}/status", response_model=UserListItem)
def set_user_status(
    user_id: int,
    payload: UserStatusUpdate,
    actor: User = Depends(require_permission("users.suspend")),
    db: Session = Depends(get_db),
) -> UserListItem:
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")
    if payload.confirmation != target.user_number:
        raise HTTPException(status_code=422, detail="Onay için kullanıcı numarasını eksiksiz girin.")
    if target.is_founder and actor.id != target.id:
        raise HTTPException(status_code=403, detail="Kurucu hesabı başka yöneticiler tarafından değiştirilemez.")
    target.status = AccountStatus(payload.status)
    write_audit(
        db, "admin.user_status_changed", actor_id=actor.id, target_user_id=target.id,
        detail=f"Hesap durumu {target.status.value} olarak değiştirildi.",
    )
    db.commit()
    db.refresh(target)
    return _item(target)


@router.get("/logs")
def list_logs(
    limit: int = Query(default=100, ge=1, le=200),
    _: User = Depends(require_permission("logs.view")), db: Session = Depends(get_db),
) -> list[dict]:
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [{
        "id": log.id, "action": log.action, "success": log.success, "detail": log.detail,
        "actor_id": log.actor_id, "target_user_id": log.target_user_id, "created_at": log.created_at,
    } for log in logs]


@router.post("/users/{user_id}/role")
def set_role(
    user_id: int, role: Role, confirmation: str,
    actor: User = Depends(require_permission("admins.assign")), db: Session = Depends(get_db),
) -> dict:
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")
    if not actor.is_founder:
        raise HTTPException(status_code=403, detail="Yönetici rolü yalnızca kurucu tarafından değiştirilebilir.")
    if target.is_founder and role != Role.FOUNDER:
        raise HTTPException(status_code=403, detail="Kurucu rolü kaldırılamaz.")
    if confirmation != target.user_number:
        raise HTTPException(status_code=422, detail="Onay için kullanıcı numarasını girin.")
    target.role = role
    write_audit(db, "admin.role_changed", actor_id=actor.id, target_user_id=target.id, detail=f"Rol {role.value} olarak değiştirildi.")
    db.commit()
    return {"ok": True, "message": "Rol güncellendi."}
