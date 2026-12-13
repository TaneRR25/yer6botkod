from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Notification


def notify(db: Session, user_id: int, title: str, body: str, *, kind: str = "info") -> Notification:
    item = Notification(user_id=user_id, title=title, body=body, kind=kind)
    db.add(item)
    return item
