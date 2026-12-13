from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import get_settings
from app.database import get_db
from app.models import (
    CannedResponse,
    KnowledgeArticle,
    Notification,
    PrivacyRequest,
    SupportAttachment,
    SupportAutomation,
    SupportMessage,
    SupportTicket,
    User,
)
from app.permissions import has_permission
from app.services.audit import write_audit

router = APIRouter()
logger = logging.getLogger(__name__)

CATEGORIES = {"account", "payment", "game", "technical", "security", "other"}
PRIORITIES = {"low", "normal", "high", "urgent"}
STATUSES = {"open", "answered", "waiting", "closed"}


class TicketCreate(BaseModel):
    subject: str = Field(min_length=4, max_length=160)
    message: str = Field(min_length=5, max_length=3000)
    category: str = "other"
    priority: str = "normal"


class MessageCreate(BaseModel):
    message: str = Field(min_length=1, max_length=3000)


class TicketUpdate(BaseModel):
    status: str | None = Field(default=None, pattern="^(open|answered|waiting|closed)$")
    category: str | None = None
    priority: str | None = Field(default=None, pattern="^(low|normal|high|urgent)$")
    assignee_id: int | None = None


class RatingCreate(BaseModel):
    score: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)


class CannedCreate(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    body: str = Field(min_length=2, max_length=3000)
    category: str = "general"


class ArticleCreate(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    body: str = Field(min_length=2, max_length=10000)
    category: str = "general"
    keywords: str = Field(default="", max_length=500)
    published: bool = True


class AutomationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    keyword: str = Field(min_length=1, max_length=200)
    category: str | None = None
    priority: str | None = Field(default=None, pattern="^(low|normal|high|urgent)$")
    assignee_id: int | None = None
    enabled: bool = True


class PrivacyCreate(BaseModel):
    request_type: str = Field(pattern="^(export|delete)$")
    detail: str = Field(default="", max_length=1000)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _can(user: User, permission: str) -> bool:
    return has_permission(user.role, permission)


def _ticket_summary(ticket: SupportTicket, user: User | None, db: Session) -> dict:
    last_message = db.query(SupportMessage).filter_by(ticket_id=ticket.id).order_by(
        SupportMessage.created_at.desc(), SupportMessage.id.desc()
    ).first()
    assignee = db.get(User, ticket.assignee_id) if ticket.assignee_id else None
    attachment_count = db.query(SupportAttachment).filter_by(ticket_id=ticket.id).count()
    sla_due = ticket.sla_due_at
    if sla_due is not None and sla_due.tzinfo is None:
        sla_due = sla_due.replace(tzinfo=timezone.utc)
    sla_breached = bool(sla_due and sla_due < _utc_now() and ticket.status not in {"closed"})
    return {
        "id": ticket.id,
        "ticket_number": ticket.ticket_number,
        "user_id": ticket.user_id,
        "user_name": user.full_name if user else "Silinmiş kullanıcı",
        "user_number": user.user_number if user else None,
        "subject": ticket.subject,
        "status": ticket.status,
        "category": ticket.category,
        "priority": ticket.priority,
        "assignee_id": ticket.assignee_id,
        "assignee_name": assignee.full_name if assignee else None,
        "sla_due_at": ticket.sla_due_at,
        "sla_breached": sla_breached,
        "first_response_at": ticket.first_response_at,
        "resolved_at": ticket.resolved_at,
        "satisfaction_score": ticket.satisfaction_score,
        "created_at": ticket.created_at,
        "updated_at": ticket.updated_at,
        "last_message": last_message.body if last_message else "",
        "attachment_count": attachment_count,
    }


def _send_webhook(event: str, payload: dict) -> None:
    url = getattr(get_settings(), "support_webhook_url", "")
    if not url:
        return
    try:
        httpx.post(url, json={"event": event, "data": payload}, timeout=5)
    except httpx.HTTPError:
        logger.warning("Support webhook delivery failed: %s", event)


def _telegram(owner: User, ticket: SupportTicket, body: str) -> tuple[bool, str | None]:
    settings = get_settings()
    if not settings.bot_token:
        return False, "BOT_TOKEN ayarlı değil; yanıt siteye kaydedildi ancak Telegram bildirimi gönderilemedi."
    text = (
        f"📩 {ticket.ticket_number} numaralı destek talebinize yanıt geldi.\n\n"
        f"Talep: {ticket.subject}\n"
        f"Yanıt: {body}\n\n"
        "Devam etmek için Yer6Bot kullanıcı panelindeki Destek bölümünü açın."
    )
    try:
        response = httpx.post(
            f"https://api.telegram.org/bot{settings.bot_token}/sendMessage",
            json={"chat_id": owner.telegram_id, "text": text},
            timeout=10,
        )
        response.raise_for_status()
        if not response.json().get("ok"):
            raise ValueError("Telegram API mesajı kabul etmedi.")
        return True, None
    except (httpx.HTTPError, ValueError):
        logger.warning("Telegram support reply notification failed for %s", ticket.ticket_number)
        return False, "Yanıt siteye kaydedildi ancak Telegram bildirimi gönderilemedi."


@router.get("/tickets")
def list_tickets(
    status: str | None = Query(default=None, pattern="^(open|answered|waiting|closed)$"),
    category: str | None = None,
    priority: str | None = None,
    q: str = Query(default="", max_length=100),
    assigned_to_me: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    statement = db.query(SupportTicket)
    if not _can(user, "support.view"):
        statement = statement.filter(SupportTicket.user_id == user.id)
    if status:
        statement = statement.filter(SupportTicket.status == status)
    if category:
        statement = statement.filter(SupportTicket.category == category)
    if priority:
        statement = statement.filter(SupportTicket.priority == priority)
    if assigned_to_me and _can(user, "support.view"):
        statement = statement.filter(SupportTicket.assignee_id == user.id)
    if q.strip():
        term = f"%{q.strip()}%"
        statement = statement.filter(SupportTicket.subject.ilike(term))
    tickets = statement.order_by(SupportTicket.priority.desc(), SupportTicket.updated_at.desc()).limit(300).all()
    users = {u.id: u for u in db.query(User).filter(User.id.in_([t.user_id for t in tickets])).all()} if tickets else {}
    return [_ticket_summary(ticket, users.get(ticket.user_id), db) for ticket in tickets]


@router.get("/dashboard")
def support_dashboard(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not _can(user, "support.view"):
        raise HTTPException(status_code=403, detail="Destek merkezi için yetkiniz bulunmamaktadır.")
    now = _utc_now()
    tickets = db.query(SupportTicket).all()
    def breached(ticket: SupportTicket) -> bool:
        due = ticket.sla_due_at
        if due is None:
            return False
        if due.tzinfo is None:
            due = due.replace(tzinfo=timezone.utc)
        return due < now and ticket.status != "closed"
    return {
        "total": len(tickets),
        "open": sum(t.status in {"open", "waiting"} for t in tickets),
        "answered": sum(t.status == "answered" for t in tickets),
        "closed": sum(t.status == "closed" for t in tickets),
        "urgent": sum(t.priority == "urgent" and t.status != "closed" for t in tickets),
        "sla_breached": sum(breached(t) for t in tickets),
        "unassigned": sum(t.assignee_id is None and t.status != "closed" for t in tickets),
        "average_rating": round(sum(t.satisfaction_score or 0 for t in tickets) / max(sum(t.satisfaction_score is not None for t in tickets), 1), 2),
    }


@router.post("/tickets", status_code=201)
def create_ticket(payload: TicketCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    subject, body = payload.subject.strip(), payload.message.strip()
    category = payload.category if payload.category in CATEGORIES else "other"
    priority = payload.priority if payload.priority in PRIORITIES else "normal"
    if len(subject) < 4 or len(body) < 5:
        raise HTTPException(status_code=422, detail="Konu en az 4, açıklama en az 5 karakter olmalıdır.")
    sla_hours = {"low": 48, "normal": 24, "high": 8, "urgent": 2}[priority]

    ticket = SupportTicket(
        user_id=user.id, subject=subject, category=category, priority=priority,
        sla_due_at=_utc_now() + timedelta(hours=sla_hours),
    )
    db.add(ticket)
    db.flush()
    db.add(SupportMessage(ticket_id=ticket.id, sender_id=user.id, sender_name=user.full_name,
                         sender_role=user.role.value, body=body))

    for rule in db.query(SupportAutomation).filter_by(enabled=True).all():
        haystack = f"{subject} {body}".lower()
        if rule.keyword.lower() in haystack:
            if rule.category:
                ticket.category = rule.category
            if rule.priority:
                ticket.priority = rule.priority
            if rule.assignee_id:
                assignee = db.get(User, rule.assignee_id)
                if assignee:
                    ticket.assignee_id = assignee.id

    write_audit(db, "support.ticket_created", actor_id=user.id, target_user_id=user.id,
                detail=f"{ticket.ticket_number} numaralı destek talebi oluşturuldu.")
    db.commit()
    db.refresh(ticket)
    summary = _ticket_summary(ticket, user, db)
    _send_webhook("ticket.created", summary)
    return summary


@router.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    ticket = db.get(SupportTicket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Destek talebi bulunamadı.")
    if ticket.user_id != user.id and not _can(user, "support.view"):
        raise HTTPException(status_code=404, detail="Destek talebi bulunamadı.")
    owner = db.get(User, ticket.user_id)
    messages = db.query(SupportMessage).filter_by(ticket_id=ticket.id).order_by(
        SupportMessage.created_at, SupportMessage.id
    ).all()
    attachments = db.query(SupportAttachment).filter_by(ticket_id=ticket.id).order_by(SupportAttachment.created_at).all()
    return {
        **_ticket_summary(ticket, owner, db),
        "messages": [{"id": m.id, "sender_name": m.sender_name, "sender_role": m.sender_role,
                      "body": m.body, "created_at": m.created_at} for m in messages],
        "attachments": [{"id": a.id, "filename": a.filename, "content_type": a.content_type,
                         "size_bytes": a.size_bytes, "url": f"/uploads/{Path(a.storage_path).name}",
                         "created_at": a.created_at} for a in attachments],
    }


@router.post("/tickets/{ticket_id}/messages", status_code=201)
def add_message(ticket_id: int, payload: MessageCreate, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)) -> dict:
    ticket = db.get(SupportTicket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Destek talebi bulunamadı.")
    is_owner = ticket.user_id == user.id
    is_support_reply = _can(user, "support.reply")
    if not is_owner and not is_support_reply:
        raise HTTPException(status_code=404, detail="Destek talebi bulunamadı.")
    if ticket.status == "closed" and not is_support_reply:
        raise HTTPException(status_code=409, detail="Kapalı destek talebine yanıt gönderilemez.")
    body = payload.message.strip()
    if not body:
        raise HTTPException(status_code=422, detail="Yanıt boş olamaz.")
    message = SupportMessage(ticket_id=ticket.id, sender_id=user.id, sender_name=user.full_name,
                             sender_role=user.role.value, body=body)
    db.add(message)
    ticket.status = "answered" if is_support_reply else "open"
    if is_support_reply and ticket.first_response_at is None:
        ticket.first_response_at = _utc_now()
    db.add(Notification(
        user_id=ticket.user_id,
        title=f"{ticket.ticket_number} destek talebine yanıt geldi",
        body=f"Yanıt: {body}" if is_support_reply else f"{ticket.ticket_number} talebine yeni bir mesaj eklendi.",
        kind="support",
    ))
    write_audit(db, "support.ticket_replied", actor_id=user.id, target_user_id=ticket.user_id,
                detail=f"{ticket.ticket_number} numaralı destek talebine mesaj eklendi.")
    db.commit()
    db.refresh(message)
    telegram_notified, telegram_notice = (False, None)
    if is_support_reply:
        telegram_notified, telegram_notice = _telegram(db.get(User, ticket.user_id), ticket, body)
    result = {"id": message.id, "sender_name": message.sender_name, "sender_role": message.sender_role,
              "body": message.body, "created_at": message.created_at,
              "telegram_notified": telegram_notified, "telegram_notice": telegram_notice}
    _send_webhook("ticket.replied", result)
    return result


@router.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: int, payload: TicketUpdate, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> dict:
    if not _can(user, "support.reply"):
        raise HTTPException(status_code=403, detail="Destek taleplerini yönetme yetkiniz bulunmamaktadır.")
    ticket = db.get(SupportTicket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Destek talebi bulunamadı.")
    if payload.status:
        ticket.status = payload.status
        if payload.status == "closed":
            ticket.resolved_at = _utc_now()
    if payload.category:
        ticket.category = payload.category
    if payload.priority:
        ticket.priority = payload.priority
    if payload.assignee_id is not None:
        assignee = db.get(User, payload.assignee_id)
        if not assignee or not _can(assignee, "support.reply"):
            raise HTTPException(status_code=422, detail="Atama için destek yetkilisi seçin.")
        ticket.assignee_id = assignee.id
    write_audit(db, "support.ticket_updated", actor_id=user.id, target_user_id=ticket.user_id,
                detail=f"{ticket.ticket_number} talep bilgileri güncellendi.")
    db.commit()
    db.refresh(ticket)
    owner = db.get(User, ticket.user_id)
    summary = _ticket_summary(ticket, owner, db)
    _send_webhook("ticket.updated", summary)
    return summary


@router.post("/tickets/{ticket_id}/rating")
def rate_ticket(ticket_id: int, payload: RatingCreate, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)) -> dict:
    ticket = db.get(SupportTicket, ticket_id)
    if not ticket or ticket.user_id != user.id:
        raise HTTPException(status_code=404, detail="Destek talebi bulunamadı.")
    if ticket.status != "closed":
        raise HTTPException(status_code=409, detail="Puanlama yalnızca kapalı talepler için yapılabilir.")
    ticket.satisfaction_score = payload.score
    ticket.satisfaction_comment = payload.comment.strip()
    db.commit()
    return {"ok": True, "message": "Geri bildiriminiz kaydedildi."}


@router.post("/tickets/{ticket_id}/attachments")
async def upload_attachment(ticket_id: int, file: UploadFile = File(...),
                            user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    ticket = db.get(SupportTicket, ticket_id)
    if not ticket or (ticket.user_id != user.id and not _can(user, "support.view")):
        raise HTTPException(status_code=404, detail="Destek talebi bulunamadı.")
    allowed = {"image/jpeg", "image/png", "image/webp", "application/pdf",
               "text/plain", "application/zip", "application/json"}
    if file.content_type not in allowed:
        raise HTTPException(status_code=422, detail="Dosya türüne izin verilmiyor.")
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Dosya boyutu 10 MB sınırını aşamaz.")
    upload_dir = Path(__file__).resolve().parents[3] / "frontend" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{ticket.ticket_number}-{uuid4().hex}-{Path(file.filename or 'dosya').name}"
    safe_name = "".join(c for c in safe_name if c.isalnum() or c in ".-_")
    path = upload_dir / safe_name
    path.write_bytes(data)
    attachment = SupportAttachment(ticket_id=ticket.id, uploader_id=user.id,
                                   filename=file.filename or safe_name, content_type=file.content_type,
                                   size_bytes=len(data), storage_path=str(path))
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    return {"id": attachment.id, "filename": attachment.filename, "url": f"/uploads/{safe_name}",
            "size_bytes": attachment.size_bytes}


@router.get("/canned")
def list_canned(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    if not _can(user, "support.reply"):
        raise HTTPException(status_code=403, detail="Bu işlem için yetkiniz bulunmamaktadır.")
    return [{"id": r.id, "title": r.title, "body": r.body, "category": r.category}
            for r in db.query(CannedResponse).order_by(CannedResponse.title).all()]


@router.post("/canned")
def create_canned(payload: CannedCreate, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> dict:
    if not _can(user, "support.reply"):
        raise HTTPException(status_code=403, detail="Bu işlem için yetkiniz bulunmamaktadır.")
    item = CannedResponse(title=payload.title.strip(), body=payload.body.strip(),
                          category=payload.category, created_by_id=user.id)
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "title": item.title, "body": item.body, "category": item.category}


@router.get("/knowledge")
def search_knowledge(q: str = Query(default="", max_length=200),
                     user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    statement = db.query(KnowledgeArticle).filter_by(published=True)
    if q.strip():
        term = f"%{q.strip()}%"
        statement = statement.filter(KnowledgeArticle.title.ilike(term) |
                                     KnowledgeArticle.body.ilike(term) |
                                     KnowledgeArticle.keywords.ilike(term))
    return [{"id": a.id, "title": a.title, "body": a.body, "category": a.category}
            for a in statement.order_by(KnowledgeArticle.title).limit(50).all()]


@router.post("/knowledge")
def create_article(payload: ArticleCreate, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> dict:
    if not _can(user, "support.reply"):
        raise HTTPException(status_code=403, detail="Bu işlem için yetkiniz bulunmamaktadır.")
    article = KnowledgeArticle(title=payload.title.strip(), body=payload.body.strip(),
                               category=payload.category, keywords=payload.keywords.strip(),
                               published=payload.published)
    db.add(article)
    db.commit()
    db.refresh(article)
    return {"id": article.id, "title": article.title, "body": article.body, "category": article.category}


@router.get("/automations")
def list_automations(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    if not _can(user, "support.reply"):
        raise HTTPException(status_code=403, detail="Bu işlem için yetkiniz bulunmamaktadır.")
    return [{"id": r.id, "name": r.name, "keyword": r.keyword, "category": r.category,
             "priority": r.priority, "assignee_id": r.assignee_id, "enabled": r.enabled}
            for r in db.query(SupportAutomation).order_by(SupportAutomation.name).all()]


@router.post("/automations")
def create_automation(payload: AutomationCreate, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> dict:
    if not _can(user, "support.reply"):
        raise HTTPException(status_code=403, detail="Bu işlem için yetkiniz bulunmamaktadır.")
    rule = SupportAutomation(name=payload.name.strip(), keyword=payload.keyword.strip(),
                             category=payload.category, priority=payload.priority,
                             assignee_id=payload.assignee_id, enabled=payload.enabled)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return {"id": rule.id, "name": rule.name, "keyword": rule.keyword, "enabled": rule.enabled}


@router.post("/privacy")
def create_privacy(payload: PrivacyCreate, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> dict:
    detail = payload.detail.strip()
    request = PrivacyRequest(user_id=user.id, request_type=payload.request_type, detail=detail)
    db.add(request)
    write_audit(db, f"privacy.{payload.request_type}", actor_id=user.id, target_user_id=user.id,
                detail="Kullanıcı veri talebi oluşturdu.")
    db.commit()
    db.refresh(request)
    return {"id": request.id, "request_type": request.request_type, "status": request.status,
            "message": "Veri talebiniz kaydedildi. Yetkili incelemeden sonra işlemi tamamlayacaktır."}
