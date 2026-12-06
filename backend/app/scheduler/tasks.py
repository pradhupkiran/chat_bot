"""Celery tasks: AI replies, document indexing, campaign sending."""
import random
from datetime import datetime, timezone, date

from .celery_app import celery_app
from ..db import SessionLocal
from ..config import settings
from ..models import (
    Campaign, Contact, CampaignSend, Document, DocChunk, Conversation,
)
from ..services import process_inbound, send_outbound, get_or_create_conversation
from ..settings_store import wa_config
from .rules import due_contacts


# ---------------- AI reply ----------------
@celery_app.task(name="app.scheduler.tasks.process_incoming")
def process_incoming(message_id: int):
    db = SessionLocal()
    try:
        return process_inbound(db, message_id)
    finally:
        db.close()


# ---------------- document indexing ----------------
@celery_app.task(name="app.scheduler.tasks.index_document")
def index_document(document_id: int):
    from ..rag.extract import extract_text
    from ..rag.chunk import chunk_text
    from ..rag.embed import embed_passages

    db = SessionLocal()
    try:
        doc = db.get(Document, document_id)
        if not doc:
            return {"error": "document not found"}
        doc.status = "indexing"
        doc.error = ""
        db.commit()

        # clear any previous chunks
        db.query(DocChunk).filter(DocChunk.document_id == doc.id).delete()
        db.commit()

        try:
            text = extract_text(doc.path, doc.mime)
            chunks = chunk_text(text)
            vectors = embed_passages(chunks)
            for i, (ch, vec) in enumerate(zip(chunks, vectors)):
                db.add(DocChunk(document_id=doc.id, ordinal=i, text=ch, embedding=vec))
            doc.chunk_count = len(chunks)
            doc.status = "indexed"
            db.commit()
            return {"indexed": len(chunks)}
        except Exception as e:
            db.rollback()
            doc = db.get(Document, document_id)
            doc.status = "error"
            doc.error = str(e)[:500]
            db.commit()
            return {"error": doc.error}
    finally:
        db.close()


# ---------------- campaigns ----------------
def _render(body: str, contact: Contact) -> str:
    return (body or "").replace("{name}", contact.name or "").replace(
        "{product}", contact.product or ""
    ).replace("{city}", contact.city or "")


def _in_business_hours() -> bool:
    h = datetime.now().hour
    return settings.business_hour_start <= h < settings.business_hour_end


@celery_app.task(name="app.scheduler.tasks.evaluate_campaigns")
def evaluate_campaigns():
    """Beat task: find due contacts per active campaign and dispatch sends."""
    db = SessionLocal()
    dispatched = 0
    try:
        # daily cap: how many campaign messages already sent today
        today = date.today()
        sent_today = (
            db.query(CampaignSend)
            .filter(CampaignSend.status == "sent")
            .filter(CampaignSend.sent_at >= datetime(today.year, today.month, today.day, tzinfo=timezone.utc))
            .count()
        )
        remaining = max(0, settings.send_daily_cap - sent_today)
        if remaining == 0:
            return {"dispatched": 0, "reason": "daily cap reached"}

        offset = 0
        for campaign in db.query(Campaign).filter(Campaign.active.is_(True)):
            if remaining <= 0:
                break
            for contact in due_contacts(db, campaign):
                if remaining <= 0:
                    break
                # reserve the send (unique constraint prevents duplicates across beats)
                cs = CampaignSend(campaign_id=campaign.id, contact_id=contact.id, status="queued")
                db.add(cs)
                try:
                    db.commit()
                except Exception:
                    db.rollback()
                    continue  # already queued/sent by a previous beat
                # space messages out to look human; honour business hours
                delay = offset
                offset += random.randint(settings.send_min_delay_sec, settings.send_max_delay_sec)
                send_campaign_message.apply_async(args=[campaign.id, contact.id], countdown=delay)
                remaining -= 1
                dispatched += 1
        return {"dispatched": dispatched}
    finally:
        db.close()


@celery_app.task(name="app.scheduler.tasks.send_campaign_message")
def send_campaign_message(campaign_id: int, contact_id: int):
    db = SessionLocal()
    try:
        # respect business hours: if outside, retry in 30 min
        if not _in_business_hours():
            send_campaign_message.apply_async(args=[campaign_id, contact_id], countdown=1800)
            return {"deferred": "outside business hours"}

        campaign = db.get(Campaign, campaign_id)
        contact = db.get(Contact, contact_id)
        cs = (
            db.query(CampaignSend)
            .filter(CampaignSend.campaign_id == campaign_id, CampaignSend.contact_id == contact_id)
            .one_or_none()
        )
        if not campaign or not contact or contact.opted_out:
            if cs:
                cs.status = "skipped"
                db.commit()
            return {"skipped": True}

        conv = get_or_create_conversation(db, contact)
        if conv.ai_paused:  # human is handling this chat — don't interrupt
            if cs:
                cs.status = "skipped"
                db.commit()
            return {"skipped": "human conversation active"}

        body = campaign.body_ml or campaign.body_en
        text = _render(body, contact)

        cfg = wa_config(db)
        # cloud api + template needed outside the 24h window
        if cfg.get("provider") == "cloud" and campaign.template_name:
            from ..whatsapp import get_wa_provider
            provider = get_wa_provider(cfg)
            try:
                provider.send_template(contact.phone, campaign.template_name,
                                       "ml" if campaign.body_ml else "en",
                                       [contact.name or "", contact.product or ""])
                status = "sent"
            except Exception:
                status = "failed"
            msg = Message_stub(db, conv, text, status)  # noqa
        else:
            msg = send_outbound(db, conv, text, sent_by="campaign")
            status = msg.status

        if cs:
            cs.status = "sent" if status == "sent" else "failed"
            cs.sent_at = datetime.now(timezone.utc)
            db.commit()
        return {"status": status}
    finally:
        db.close()


def Message_stub(db, conv, text, status):
    """Record a template send as an outbound message."""
    from ..models import Message
    m = Message(conversation_id=conv.id, direction="out", body=text, sent_by="campaign", status=status)
    db.add(m)
    db.commit()
    db.refresh(m)
    return m
