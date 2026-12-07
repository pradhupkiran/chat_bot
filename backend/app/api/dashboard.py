from datetime import datetime, timedelta, timezone
from typing import Annotated
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from ..db import get_db
from ..models import User, Message, Lead, Contact, CampaignSend, ROLE_ADMIN
from ..security import current_user
from ..settings_store import tag_defs

router = APIRouter(prefix="/dashboard", tags=["dashboard"])



def _since(days: int):
    return datetime.now(timezone.utc) - timedelta(days=days)


def _range_stats(db: Session, days: int) -> dict:
    since = _since(days)
    hot_tags = [t["name"] for t in tag_defs(db) if t.get("hot")]
    sent = db.query(Message).filter(Message.direction == "out", Message.created_at >= since).count()
    replies = db.query(Message).filter(Message.direction == "in", Message.created_at >= since).count()
    hot = db.query(Lead).filter(Lead.created_at >= since, Lead.tag.in_(hot_tags)).count()
    demos = db.query(Lead).filter(Lead.created_at >= since, Lead.tag == "demo_requested").count()
    won = db.query(Lead).filter(Lead.created_at >= since, Lead.status == "won").count()
    return {
        "messages_sent": sent,
        "replies": replies,
        "reply_rate": round(replies / sent, 3) if sent else 0.0,
        "hot_leads": hot,
        "demos": demos,
        "sales": won,
    }


@router.get("/stats")
def stats(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    data = {
        "today": _range_stats(db, 1),
        "last_7_days": _range_stats(db, 7),
        "last_30_days": _range_stats(db, 30),
        "totals": {
            "contacts": db.query(Contact).count(),
            "opted_out": db.query(Contact).filter(Contact.opted_out.is_(True)).count(),
            "open_leads": db.query(Lead).filter(Lead.status.in_(["new", "assigned"])).count(),
        },
    }
    # per-salesperson lead counts
    per_sales = (
        db.query(User.name, User.id, func.count(Lead.id))
        .outerjoin(Lead, Lead.assigned_user_id == User.id)
        .group_by(User.id).all()
    )
    data["per_salesperson"] = [{"user_id": uid, "name": name, "leads": cnt} for name, uid, cnt in per_sales]
    return data
