from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, Lead, Contact, Conversation, ROLE_ADMIN
from ..security import current_user
from ..schemas import LeadUpdate, lead_out

router = APIRouter(prefix="/leads", tags=["leads"])

# "positive" tags shown first on the leads board
POSITIVE = ["interested", "demo_requested", "call_back_later"]


@router.get("")
def list_leads(db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)],
               status: str = "", mine: bool = False):
    q = db.query(Lead)
    if user.role != ROLE_ADMIN:
        q = q.filter(Lead.assigned_user_id == user.id)
    elif mine:
        q = q.filter(Lead.assigned_user_id == user.id)
    if status:
        q = q.filter(Lead.status == status)
    leads = q.order_by(Lead.created_at.desc()).limit(500).all()

    # positive tags first, then by recency
    def sort_key(l):
        try:
            pri = POSITIVE.index(l.tag)
        except ValueError:
            pri = len(POSITIVE)
        return (pri, -l.id)

    leads.sort(key=sort_key)
    return [lead_out(l, db.get(Contact, l.contact_id)) for l in leads]


@router.patch("/{lead_id}")
def update_lead(lead_id: int, body: LeadUpdate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Not found")
    data = body.model_dump(exclude_unset=True)
    if "assigned_user_id" in data:
        lead.assigned_user_id = data["assigned_user_id"]
        if lead.status == "new" and data["assigned_user_id"]:
            lead.status = "assigned"
        if lead.conversation_id:  # keep the conversation's owner in sync
            conv = db.get(Conversation, lead.conversation_id)
            if conv:
                conv.assigned_user_id = data["assigned_user_id"]
    for k in ("status", "note", "callback_date"):
        if k in data:
            setattr(lead, k, data[k])
    db.commit()
    return lead_out(lead, db.get(Contact, lead.contact_id))
