"""Decide which contacts are due for a campaign today."""
from datetime import date, datetime, timedelta, timezone
from dateutil.relativedelta import relativedelta
from sqlalchemy.orm import Session

from ..models import Campaign, Contact, CampaignSend, GroupMember, Group
from ..groups import resolve


def _group_contacts(db: Session, group: Group):
    if group.kind == "smart":
        return resolve(db, group.rule).all()
    ids = [m.contact_id for m in db.query(GroupMember).filter(GroupMember.group_id == group.id)]
    if not ids:
        return []
    return db.query(Contact).filter(Contact.id.in_(ids), Contact.opted_out.is_(False)).all()


def due_contacts(db: Session, campaign: Campaign) -> list[Contact]:
    group = db.get(Group, campaign.group_id)
    if not group:
        return []
    candidates = _group_contacts(db, group)
    trig = campaign.trigger or {}
    today = date.today()
    due: list[Contact] = []

    # contacts already sent this campaign (unique constraint also guards double sends)
    sent_ids = {
        cs.contact_id for cs in db.query(CampaignSend).filter(CampaignSend.campaign_id == campaign.id)
    }

    for c in candidates:
        if c.id in sent_ids or c.opted_out:
            continue

        if campaign.trigger_type == "one_off_date":
            target = trig.get("date")
            if target and today >= date.fromisoformat(target):
                due.append(c)

        elif campaign.trigger_type == "relative_purchase":
            if not c.last_purchase_date:
                continue
            months = int(trig.get("months", 0))
            days = int(trig.get("days", 0))
            anniversary = c.last_purchase_date + relativedelta(months=months, days=days)
            if anniversary <= today:  # due on/after the anniversary
                due.append(c)

        elif campaign.trigger_type == "status_based":
            want = trig.get("status")
            days_after = int(trig.get("days_after", 0))
            if c.status != want:
                continue
            changed = c.status_changed_at
            if changed is None:
                due.append(c)
                continue
            if changed.tzinfo is None:
                changed = changed.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) - changed >= timedelta(days=days_after):
                due.append(c)

    return due
