from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, Lead, Contact, Conversation, ROLE_ADMIN
from ..security import current_user
from ..schemas import LeadUpdate, lead_out
from ..settings_store import tag_defs
from ..notify import notify

router = APIRouter(prefix="/leads", tags=["leads"])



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

    # hot tags first (Settings → Reply tags), then by recency
    hot = [t["name"] for t in tag_defs(db) if t.get("hot")]

    def sort_key(l):
        pri = hot.index(l.tag) if l.tag in hot else len(hot)
        return (pri, -l.id)

    leads.sort(key=sort_key)
    return [lead_out(l, db.get(Contact, l.contact_id)) for l in leads]


@router.patch("/{lead_id}")
def update_lead(lead_id: int, body: LeadUpdate, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Not found")
    data = body.model_dump(exclude_unset=True)
    if user.role != ROLE_ADMIN:
        # salespeople update their own leads (status, note, call-back) but don't reassign
        if lead.assigned_user_id != user.id:
            raise HTTPException(status_code=403, detail="Not your lead")
        if "assigned_user_id" in data:
            raise HTTPException(status_code=403, detail="Only an admin can reassign leads")
    if "assigned_user_id" in data:
        new_owner = data["assigned_user_id"]
        if new_owner and new_owner != lead.assigned_user_id and new_owner != user.id:
            contact = db.get(Contact, lead.contact_id)
            link = f"/inbox?c={lead.conversation_id}" if lead.conversation_id else "/leads"
            notify(db, [new_owner], "assigned", f"Lead assigned to you: {contact.name or contact.phone}",
                   lead.reason or (lead.tag or "").replace("_", " "), link, commit=False)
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
