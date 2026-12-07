"""The signed-in user's in-panel alerts (bell icon)."""
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, Notification
from ..security import current_user

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _out(n: Notification) -> dict:
    return {"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "link": n.link,
            "read": n.read_at is not None, "created_at": n.created_at.isoformat() if n.created_at else None}


@router.get("")
def list_notifications(db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)],
                       limit: int = 30):
    q = db.query(Notification).filter(Notification.user_id == user.id)
    unread = q.filter(Notification.read_at.is_(None)).count()
    items = q.order_by(Notification.id.desc()).limit(min(max(limit, 1), 100)).all()
    return {"unread": unread, "items": [_out(n) for n in items]}


@router.post("/{notification_id}/read")
def mark_read(notification_id: int, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    if n.read_at is None:
        n.read_at = datetime.now(timezone.utc)
        db.commit()
    return {"ok": True}


@router.post("/read-all")
def mark_all_read(db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    n = (
        db.query(Notification)
        .filter(Notification.user_id == user.id, Notification.read_at.is_(None))
        .update({Notification.read_at: datetime.now(timezone.utc)}, synchronize_session=False)
    )
    db.commit()
    return {"ok": True, "marked": n}
