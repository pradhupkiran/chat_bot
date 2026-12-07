"""Celery tasks: AI replies, document indexing, campaign sending."""
import random
from datetime import datetime, timezone

from .celery_app import celery_app
from ..db import SessionLocal
from ..config import settings
from ..models import (
    Campaign, Contact, CampaignSend, Document, DocChunk, Conversation,
)
from ..services import process_inbound, send_outbound, get_or_create_conversation
from ..settings_store import wa_config
from ..utils import local_now
from .rules import due_contacts, due_followups


# ---------------- AI reply ----------------
@celery_app.task(name="app.scheduler.tasks.process_incoming")
def process_incoming(message_id: int):
    db = SessionLocal()
    try:
        return process_inbound(db, message_id)
    finally:
        db.close()


# ---------------- knowledge-base search ----------------
@celery_app.task(name="app.scheduler.tasks.search_kb")
def search_kb(question: str, k: int = 6) -> list[dict]:
    """Vector search for the KB Test box.

    Runs in the worker so the ~2.5 GB embedding model is loaded only there,
    not a second time inside the api container.
    """
    from ..rag.retrieve import search

    db = SessionLocal()
    try:
        return search(db, question, k=k)
    finally:
        db.close()


# ---------------- document indexing ----------------
@celery_app.task(name="app.scheduler.tasks.index_document")
def index_document(document_id: int):
    from ..rag.extract import extract_document
    from ..rag.chunk import chunk_text
    from ..rag.embed import active_embedder
    from ..settings_store import extract_config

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
            embedder = active_embedder(db)
            text, how = extract_document(doc.path, doc.mime, extract_config(db))
            chunks = chunk_text(text)
            if not chunks:
                raise ValueError("No text found in this file. For scanned PDFs or photos, choose an "
                                 "AI provider under Settings → Knowledge base → Document extraction.")
            vectors = embed_passages_checked(embedder, chunks)
            for i, (ch, vec) in enumerate(zip(chunks, vectors)):
                db.add(DocChunk(document_id=doc.id, ordinal=i, text=ch, embedding=vec))
            doc.chunk_count = len(chunks)
            doc.embed_key = embedder.key
            doc.extracted_by = how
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


def embed_passages_checked(embedder, chunks: list[str]) -> list[list[float]]:
    vectors = embedder.embed_documents(chunks)
    if len(vectors) != len(chunks):
        raise RuntimeError(f"Embedding provider returned {len(vectors)} vectors for {len(chunks)} chunks")
    return vectors


@celery_app.task(name="app.scheduler.tasks.test_embedder")
def test_embedder() -> dict:
    """Settings 'Test embeddings' button: embed one sentence with the active embedder (in the worker)."""
    from ..rag.embed import active_embedder
    db = SessionLocal()
    try:
        emb = active_embedder(db)
        try:
            vec = emb.embed_query("ബില്ലിംഗ് സോഫ്റ്റ്‌വെയറിന്റെ വില എത്രയാണ്? What is the price?")
            return {"ok": True, "provider": emb.provider, "model": emb.model, "dims": len(vec), "label": emb.label}
        except Exception as e:
            return {"ok": False, "provider": emb.provider, "model": emb.model, "error": str(e)[:300]}
    finally:
        db.close()


# ---------------- call-back reminders ----------------
@celery_app.task(name="app.scheduler.tasks.callback_reminders")
def callback_reminders() -> dict:
    """Beat, every morning: bell alert for each open lead whose call-back date is today."""
    from ..models import Lead
    from ..notify import notify, recipients
    from ..utils import local_today
    db = SessionLocal()
    try:
        leads = (
            db.query(Lead)
            .filter(Lead.callback_date == local_today(), Lead.status.in_(("new", "assigned")))
            .all()
        )
        for lead in leads:
            contact = db.get(Contact, lead.contact_id)
            link = f"/inbox?c={lead.conversation_id}" if lead.conversation_id else "/leads"
            notify(db, recipients(db, lead.assigned_user_id), "callback",
                   f"Call back today: {contact.name or contact.phone}", lead.note or lead.reason, link,
                   commit=False)
        db.commit()
        return {"reminders": len(leads)}
    finally:
        db.close()


# ---------------- campaigns ----------------
def _render(body: str, contact: Contact) -> str:
    return (body or "").replace("{name}", contact.name or "").replace(
        "{product}", contact.product or ""
    ).replace("{city}", contact.city or "")


def _in_business_hours(now: datetime | None = None) -> bool:
    h = (now or local_now()).hour
    return settings.business_hour_start <= h < settings.business_hour_end


def _start_of_local_day(now: datetime | None = None) -> datetime:
    """Midnight today in the business timezone (tz-aware), for the daily cap."""
    now = now or local_now()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


@celery_app.task(name="app.scheduler.tasks.evaluate_campaigns")
def evaluate_campaigns():
    """Beat task: find due contacts per active campaign and dispatch sends."""
    db = SessionLocal()
    dispatched = 0
    try:
        # daily cap: how many campaign messages already sent today
        sent_today = (
            db.query(CampaignSend)
            .filter(CampaignSend.status == "sent")
            .filter(CampaignSend.sent_at >= _start_of_local_day())
            .count()
        )
        remaining = max(0, settings.send_daily_cap - sent_today)
        if remaining == 0:
            return {"dispatched": 0, "reason": "daily cap reached"}

        offset = 0
        for campaign in db.query(Campaign).filter(Campaign.active.is_(True)):
            if remaining <= 0:
                break
            work = [(c, 1) for c in due_contacts(db, campaign)] + due_followups(db, campaign)
            for contact, step in work:
                if remaining <= 0:
                    break
                # reserve the send (unique constraint prevents duplicates across beats)
                cs = CampaignSend(campaign_id=campaign.id, contact_id=contact.id, step=step, status="queued")
                db.add(cs)
                try:
                    db.commit()
                except Exception:
                    db.rollback()
                    continue  # already queued/sent by a previous beat
                # space messages out to look human; honour business hours
                delay = offset
                offset += random.randint(settings.send_min_delay_sec, settings.send_max_delay_sec)
                send_campaign_message.apply_async(args=[campaign.id, contact.id, step], countdown=delay)
                remaining -= 1
                dispatched += 1
        return {"dispatched": dispatched}
    finally:
        db.close()


@celery_app.task(name="app.scheduler.tasks.send_campaign_message")
def send_campaign_message(campaign_id: int, contact_id: int, step: int = 1):
    db = SessionLocal()
    try:
        # respect business hours: if outside, retry in 30 min
        if not _in_business_hours():
            send_campaign_message.apply_async(args=[campaign_id, contact_id, step], countdown=1800)
            return {"deferred": "outside business hours"}

        campaign = db.get(Campaign, campaign_id)
        contact = db.get(Contact, contact_id)
        cs = (
            db.query(CampaignSend)
            .filter(CampaignSend.campaign_id == campaign_id, CampaignSend.contact_id == contact_id,
                    CampaignSend.step == step)
            .one_or_none()
        )
        # what to send: the campaign itself (step 1) or one of its follow-ups
        content = campaign
        if campaign and step > 1:
            from ..models import CampaignStep
            content = (
                db.query(CampaignStep)
                .filter(CampaignStep.campaign_id == campaign_id, CampaignStep.step_no == step)
                .one_or_none()
            )
            if content is None:  # follow-up deleted after it was queued
                if cs:
                    cs.status = "skipped"
                    db.commit()
                return {"skipped": "follow-up step no longer exists"}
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

        body = content.body_ml or content.body_en
        text = _render(body, contact)

        cfg = wa_config(db)
        # cloud api + template needed outside the 24h window
        if cfg.get("provider") == "cloud" and content.template_name:
            from ..whatsapp import get_wa_provider
            provider = get_wa_provider(cfg)
            from ..templates import pick_template, template_params
            tpl = pick_template(db, content.template_name, prefer_ml=bool(content.body_ml))
            if tpl:
                language, params = tpl.language, template_params(tpl, contact)
            else:  # not in the Templates page: old behaviour
                language, params = ("ml" if content.body_ml else "en"), [contact.name or "", contact.product or ""]
            try:
                provider.send_template(contact.phone, content.template_name, language, params)
                status = "sent"
            except Exception:
                status = "failed"
            msg = Message_stub(db, conv, text, status)  # noqa
        else:
            msg = send_outbound(db, conv, text, sent_by="campaign")
            status = msg.status
            if status != "failed" and content.attachment_document_id:
                doc = db.get(Document, content.attachment_document_id)
                if doc:
                    from ..services import send_media_outbound
                    send_media_outbound(db, conv, doc.path, doc.filename, doc.mime,
                                        sent_by="campaign", document_id=doc.id)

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
