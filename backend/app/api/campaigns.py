import random
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..config import settings
from ..models import User, Campaign, CampaignSend
from ..security import current_user
from ..schemas import CampaignCreate, campaign_out
from ..scheduler.rules import due_contacts
from ..scheduler.tasks import send_campaign_message

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


@router.get("")
def list_campaigns(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    out = []
    for c in db.query(Campaign).order_by(Campaign.id.desc()):
        d = campaign_out(c)
        d["sent"] = db.query(CampaignSend).filter(
            CampaignSend.campaign_id == c.id, CampaignSend.status == "sent").count()
        d["due"] = len(due_contacts(db, c))
        out.append(d)
    return out


@router.post("")
def create_campaign(body: CampaignCreate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    c = Campaign(**body.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return campaign_out(c)


@router.patch("/{campaign_id}")
def update_campaign(campaign_id: int, body: CampaignCreate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    c = db.get(Campaign, campaign_id)
    if not c:
        raise HTTPException(status_code=404, detail="Not found")
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    db.commit()
    return campaign_out(c)


@router.delete("/{campaign_id}")
def delete_campaign(campaign_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    c = db.get(Campaign, campaign_id)
    if c:
        db.delete(c)
        db.commit()
    return {"ok": True}


@router.post("/{campaign_id}/run")
def run_now(campaign_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    """Dispatch all currently-due contacts for this campaign now (respects daily cap)."""
    c = db.get(Campaign, campaign_id)
    if not c:
        raise HTTPException(status_code=404, detail="Not found")
    dispatched = 0
    offset = 0
    cap = settings.send_daily_cap
    for contact in due_contacts(db, c):
        if dispatched >= cap:
            break
        cs = CampaignSend(campaign_id=c.id, contact_id=contact.id, status="queued")
        db.add(cs)
        try:
            db.commit()
        except Exception:
            db.rollback()
            continue
        send_campaign_message.apply_async(args=[c.id, contact.id], countdown=offset)
        offset += random.randint(settings.send_min_delay_sec, settings.send_max_delay_sec)
        dispatched += 1
    return {"dispatched": dispatched}
