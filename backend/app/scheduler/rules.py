"""Decide which contacts are due for a campaign today."""
from datetime import date, datetime, timedelta, timezone
from dateutil.relativedelta import relativedelta
from sqlalchemy.orm import Session

from ..models import (
    Campaign, CampaignStep, Contact, CampaignSend, Conversation, GroupMember, Group, Message,
)
from ..groups import resolve
from ..utils import local_today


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
    today = local_today()
    due: list[Contact] = []

    # contacts already sent this campaign (unique constraint also guards double sends)
    sent_ids = {
        cs.contact_id for cs in db.query(CampaignSend)
        .filter(CampaignSend.campaign_id == campaign.id, CampaignSend.step == 1)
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


def campaign_steps(db: Session, campaign_id: int) -> list[CampaignStep]:
    return (
        db.query(CampaignStep).filter(CampaignStep.campaign_id == campaign_id)
        .order_by(CampaignStep.step_no).all()
    )


def replied_since(db: Session, contact_id: int, since: datetime) -> bool:
    """Did the customer send us any message after `since`?"""
    return db.query(Message.id).join(Conversation, Conversation.id == Message.conversation_id).filter(
        Conversation.contact_id == contact_id,
        Message.direction == "in",
        Message.created_at > since,
    ).first() is not None


def due_followups(db: Session, campaign: Campaign, now: datetime | None = None) -> list[tuple[Contact, int]]:
    """(contact, step_no) pairs whose follow-up is due now.

    Step N is due when step N-1 was *sent* at least delay_days ago, step N was not
    sent yet, the contact has not opted out, and (if stop_on_reply) the customer
    has not written to us since step N-1.
    """
    now = now or datetime.now(timezone.utc)
    due: list[tuple[Contact, int]] = []
    for step in campaign_steps(db, campaign.id):
        prev_sends = (
            db.query(CampaignSend)
            .filter(
                CampaignSend.campaign_id == campaign.id,
                CampaignSend.step == step.step_no - 1,
                CampaignSend.status == "sent",
                CampaignSend.sent_at <= now - timedelta(days=step.delay_days),
            ).all()
        )
        if not prev_sends:
            continue
        done = {
            cs.contact_id for cs in db.query(CampaignSend).filter(
                CampaignSend.campaign_id == campaign.id, CampaignSend.step == step.step_no)
        }
        for prev in prev_sends:
            if prev.contact_id in done:
                continue
            contact = db.get(Contact, prev.contact_id)
            if not contact or contact.opted_out:
                continue
            if step.stop_on_reply and replied_since(db, contact.id, prev.sent_at):
                continue
            due.append((contact, step.step_no))
    return due
