import random
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..config import settings
from ..models import User, Campaign, CampaignSend, CampaignStep
from ..security import current_user
from ..schemas import CampaignCreate, campaign_out
from ..scheduler.rules import due_contacts, due_followups, campaign_steps, replied_since
from ..scheduler.tasks import send_campaign_message

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


@router.get("")
def list_campaigns(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    out = []
    for c in db.query(Campaign).order_by(Campaign.id.desc()):
        d = campaign_out(c, campaign_steps(db, c.id))
        sends = db.query(CampaignSend).filter(CampaignSend.campaign_id == c.id, CampaignSend.status == "sent").all()
        d["sent"] = sum(1 for s in sends if s.step == 1)
        d["sent_by_step"] = {}
        for s in sends:
            d["sent_by_step"][s.step] = d["sent_by_step"].get(s.step, 0) + 1
        # customers who wrote back after their first message from this campaign
        firsts = [s for s in sends if s.step == 1 and s.sent_at]
        d["replied"] = sum(1 for s in firsts if replied_since(db, s.contact_id, s.sent_at))
        d["due"] = len(due_contacts(db, c))
        d["followups_due"] = len(due_followups(db, c))
        out.append(d)
    return out


def _save_steps(db: Session, campaign: Campaign, steps) -> None:
    db.query(CampaignStep).filter(CampaignStep.campaign_id == campaign.id).delete()
    for i, s in enumerate(steps, start=2):
        if not (s.body_en.strip() or s.body_ml.strip() or s.template_name.strip()):
            raise HTTPException(status_code=400, detail=f"Follow-up {i - 1} needs a message")
        if not 0 <= s.delay_days <= 365:
            raise HTTPException(status_code=400, detail=f"Follow-up {i - 1}: days must be 0-365")
        db.add(CampaignStep(campaign_id=campaign.id, step_no=i, **s.model_dump()))


@router.post("")
def create_campaign(body: CampaignCreate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    c = Campaign(**body.model_dump(exclude={"steps"}))
    db.add(c)
    db.flush()
    _save_steps(db, c, body.steps)
    db.commit()
    db.refresh(c)
    return campaign_out(c, campaign_steps(db, c.id))


@router.patch("/{campaign_id}")
def update_campaign(campaign_id: int, body: CampaignCreate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    c = db.get(Campaign, campaign_id)
    if not c:
        raise HTTPException(status_code=404, detail="Not found")
    for k, v in body.model_dump(exclude={"steps"}).items():
        setattr(c, k, v)
    _save_steps(db, c, body.steps)
    db.commit()
    return campaign_out(c, campaign_steps(db, c.id))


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
        cs = CampaignSend(campaign_id=c.id, contact_id=contact.id, step=1, status="queued")
        db.add(cs)
        try:
            db.commit()
        except Exception:
            db.rollback()
            continue
        send_campaign_message.apply_async(args=[c.id, contact.id, 1], countdown=offset)
        offset += random.randint(settings.send_min_delay_sec, settings.send_max_delay_sec)
        dispatched += 1
    return {"dispatched": dispatched}
