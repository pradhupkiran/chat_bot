"""In-panel notifications (the bell in the sidebar)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from .models import Notification, User, ROLE_ADMIN


def admin_ids(db: Session) -> list[int]:
    return [u.id for u in db.query(User).filter(User.role == ROLE_ADMIN, User.active.is_(True))]


def recipients(db: Session, assigned_user_id: int | None) -> list[int]:
    """The assigned salesperson, or every active admin when nobody is assigned."""
    if assigned_user_id:
        u = db.get(User, assigned_user_id)
        if u and u.active:
            return [u.id]
    return admin_ids(db)


def notify(db: Session, user_ids: list[int], kind: str, title: str, body: str = "", link: str = "",
           commit: bool = True) -> int:
    for uid in dict.fromkeys(user_ids):  # de-duplicate, keep order
        db.add(Notification(user_id=uid, kind=kind, title=title[:255], body=body or "", link=link[:255]))
    if commit:
        db.commit()
    return len(set(user_ids))
