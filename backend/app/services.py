"""Core messaging service: inbound handling, outbound sending, handover, leads."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Contact, Conversation, Message, Lead, User, ROLE_ADMIN
from .settings_store import wa_config
from .whatsapp import get_wa_provider
from .agent.reply import generate_reply

OPT_OUT_WORDS = ["stop", "unsubscribe", "remove me", "വേണ്ട", "no more", "മതി"]


def get_or_create_contact(db: Session, phone: str, name: str = "") -> Contact:
    c = db.query(Contact).filter(Contact.phone == phone).one_or_none()
    if not c:
        c = Contact(phone=phone, name=name or "")
        db.add(c)
        db.commit()
        db.refresh(c)
    return c


def get_or_create_conversation(db: Session, contact: Contact) -> Conversation:
    conv = (
        db.execute(
            select(Conversation).where(Conversation.contact_id == contact.id)
            .order_by(Conversation.created_at.desc())
        ).scalars().first()
    )
    if not conv:
        conv = Conversation(contact_id=contact.id)
        db.add(conv)
        db.commit()
        db.refresh(conv)
    return conv


def record_inbound(db: Session, phone: str, text: str, wa_message_id: str = "", name: str = "") -> Message:
    contact = get_or_create_contact(db, phone, name)
    conv = get_or_create_conversation(db, contact)
    now = datetime.now(timezone.utc)
    conv.last_message_at = now
    conv.window_expires_at = now + timedelta(hours=24)  # 24h free-text window (cloud api)

    # opt-out detection
    if any(w in text.lower() for w in OPT_OUT_WORDS):
        contact.opted_out = True

    msg = Message(
        conversation_id=conv.id, direction="in", body=text,
        wa_message_id=wa_message_id, sent_by="", status="received",
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def send_outbound(db: Session, conv: Conversation, text: str, sent_by: str, tag: str = "") -> Message:
    contact = db.get(Contact, conv.contact_id)
    cfg = wa_config(db)
    provider = get_wa_provider(cfg)
    status = "sent"
    wa_id = ""
    try:
        res = provider.send_text(contact.phone, text)
        wa_id = res.get("wa_message_id", "")
        status = res.get("status", "sent")
    except Exception as e:  # log the failure but keep the record
        status = "failed"
        msg = Message(
            conversation_id=conv.id, direction="out", body=text, sent_by=sent_by,
            tag=tag, status=status, meta={"error": str(e)[:300]},
        )
        db.add(msg)
        db.commit()
        db.refresh(msg)
        return msg

    msg = Message(
        conversation_id=conv.id, direction="out", body=text, sent_by=sent_by,
        tag=tag, status=status, wa_message_id=wa_id,
    )
    conv.last_message_at = datetime.now(timezone.utc)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def _assignee_for(db: Session, conv: Conversation) -> User | None:
    if conv.assigned_user_id:
        return db.get(User, conv.assigned_user_id)
    # default: first active admin
    return db.query(User).filter(User.role == ROLE_ADMIN, User.active.is_(True)).first()


def create_handover_lead(db: Session, conv: Conversation, tag: str, reason: str) -> Lead:
    conv.ai_paused = True
    assignee = _assignee_for(db, conv)
    lead = Lead(
        contact_id=conv.contact_id, conversation_id=conv.id, tag=tag or "interested",
        reason=reason, status="assigned" if conv.assigned_user_id else "new",
        assigned_user_id=conv.assigned_user_id,
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)

    # best-effort WhatsApp alert to the assignee
    if assignee and assignee.phone:
        try:
            contact = db.get(Contact, conv.contact_id)
            cfg = wa_config(db)
            provider = get_wa_provider(cfg)
            provider.send_text(
                assignee.phone,
                f"🔔 New hot lead: {contact.name or contact.phone} "
                f"({tag or 'interested'}). Reason: {reason or 'customer needs attention'}.",
            )
        except Exception:
            pass
    return lead


def process_inbound(db: Session, message_id: int) -> dict:
    """Run the AI on an inbound message, send the reply, tag it, handle handover.

    Called by the Celery worker (which has the embedding model loaded).
    Returns a small dict describing what happened.
    """
    msg = db.get(Message, message_id)
    if not msg or msg.direction != "in":
        return {"skipped": "not an inbound message"}
    conv = db.get(Conversation, msg.conversation_id)
    contact = db.get(Contact, conv.contact_id)

    if contact.opted_out:
        return {"skipped": "contact opted out"}
    if conv.ai_paused:
        return {"skipped": "ai paused (human handling)"}

    result = generate_reply(db, conv, msg.body)

    # tag the inbound message with the classification
    msg.tag = result["tag"]
    db.add(msg)
    db.commit()

    if result["handover"]:
        send_outbound(db, conv, result["reply"], sent_by="ai", tag=result["tag"])
        create_handover_lead(db, conv, result["tag"], result["handover_reason"])
        return {"handover": True, "tag": result["tag"], "reason": result["handover_reason"]}

    send_outbound(db, conv, result["reply"], sent_by="ai", tag=result["tag"])
    return {"handover": False, "tag": result["tag"]}
