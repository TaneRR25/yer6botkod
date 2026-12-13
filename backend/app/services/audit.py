from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditLog

SENSITIVE_KEYS = {"token", "password", "code", "secret", "authorization"}


def _safe_meta(meta: dict | None) -> dict:
    safe: dict = {}
    for key, value in (meta or {}).items():
        safe[key] = "[redacted]" if key.lower() in SENSITIVE_KEYS else value
    return safe


def write_audit(
    db: Session,
    action: str,
    *,
    actor_id: int | None = None,
    target_user_id: int | None = None,
    detail: str = "",
    success: bool = True,
    meta: dict | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id,
        target_user_id=target_user_id,
        action=action,
        detail=detail,
        success=success,
        meta=_safe_meta(meta),
    )
    db.add(entry)
    return entry
