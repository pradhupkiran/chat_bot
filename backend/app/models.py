from datetime import datetime, date
from sqlalchemy import (
    String, Integer, Boolean, DateTime, Date, Text, ForeignKey, JSON, func, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from .db import Base

# ---- simple string "enums" (kept as plain text to avoid migration pain) ----
ROLE_ADMIN = "admin"
ROLE_SALES = "sales"

# contact pipeline status
CONTACT_STATUSES = [
    "new_lead", "contacted", "called", "demo_taken", "purchased",
    "renewal_due", "not_interested", "old_lead",
]

# reply tags. Admins can edit these in Settings (stored in app_settings "tags");
# built-in ones can be changed but not deleted (the dashboard counts them).
DEFAULT_TAG_DEFS = [
    {"name": "interested", "label": "🔥 Interested", "color": "green", "hot": True, "handover": False,
     "description": "shows buying interest or asks how to buy"},
    {"name": "demo_requested", "label": "📅 Demo requested", "color": "blue", "hot": True, "handover": True,
     "description": "asks for a demo, trial or visit"},
    {"name": "call_back_later", "label": "⏰ Call back later", "color": "amber", "hot": False, "handover": False,
     "description": "busy now, asks to be contacted later"},
    {"name": "not_interested", "label": "🚫 Not interested", "color": "slate", "hot": False, "handover": False,
     "description": "says no, not needed, already has a product"},
    {"name": "complaint", "label": "⚠️ Complaint", "color": "red", "hot": False, "handover": True,
     "description": "reports a problem, complaint or asks for a refund"},
]
BUILTIN_TAGS = [t["name"] for t in DEFAULT_TAG_DEFS]
DEFAULT_TAGS = BUILTIN_TAGS  # old name, kept for imports
TAG_COLORS = ["green", "blue", "amber", "slate", "red"]


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=ROLE_SALES)
    phone: Mapped[str] = mapped_column(String(32), default="")  # for WhatsApp handover alerts
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Contact(Base):
    __tablename__ = "contacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    shop_type: Mapped[str] = mapped_column(String(120), default="")
    city: Mapped[str] = mapped_column(String(120), default="")
    product: Mapped[str] = mapped_column(String(255), default="")
    last_purchase_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    branches: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(40), default="new_lead", index=True)
    status_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    opted_out: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    custom: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Group(Base):
    __tablename__ = "groups"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(20), default="static")  # static | smart
    rule: Mapped[dict] = mapped_column(JSON, default=dict)  # for smart groups
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GroupMember(Base):
    __tablename__ = "group_members"
    __table_args__ = (UniqueConstraint("group_id", "contact_id", name="uq_group_contact"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"), index=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id", ondelete="CASCADE"), index=True)


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(512))
    path: Mapped[str] = mapped_column(String(1024))
    mime: Mapped[str] = mapped_column(String(120), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|indexing|indexed|error
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    # which embedder made this document's vectors (rag/embed.py Embedder.key);
    # search only uses documents whose key matches the active embedder
    embed_key: Mapped[str] = mapped_column(String(512), default="", server_default="")
    # which extractor read the file: "local" or e.g. "gemini / gemini-2.5-flash"
    extracted_by: Mapped[str] = mapped_column(String(200), default="", server_default="")
    # the AI may send this file to customers who ask for it (brochure, price list...)
    shareable: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DocChunk(Base):
    __tablename__ = "doc_chunks"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    ordinal: Mapped[int] = mapped_column(Integer, default=0)
    text: Mapped[str] = mapped_column(Text)
    # no fixed size: each embedding provider/model makes vectors of its own length
    embedding = mapped_column(Vector(), nullable=True)


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[int] = mapped_column(primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(20), default="whatsapp")
    ai_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    assigned_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    window_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    direction: Mapped[str] = mapped_column(String(4))  # in | out
    body: Mapped[str] = mapped_column(Text, default="")
    wa_message_id: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(20), default="")  # queued|sent|delivered|read|failed
    tag: Mapped[str] = mapped_column(String(40), default="")
    sent_by: Mapped[str] = mapped_column(String(20), default="")  # ai|human|campaign|system
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class Lead(Base):
    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id", ondelete="CASCADE"), index=True)
    conversation_id: Mapped[int | None] = mapped_column(ForeignKey("conversations.id"), nullable=True)
    tag: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(20), default="new")  # new|assigned|won|lost
    assigned_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    note: Mapped[str] = mapped_column(Text, default="")
    callback_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class Campaign(Base):
    __tablename__ = "campaigns"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    # relative_purchase | one_off_date | status_based
    trigger_type: Mapped[str] = mapped_column(String(30), default="one_off_date")
    trigger: Mapped[dict] = mapped_column(JSON, default=dict)
    body_en: Mapped[str] = mapped_column(Text, default="")
    body_ml: Mapped[str] = mapped_column(Text, default="")
    template_name: Mapped[str] = mapped_column(String(255), default="")  # for cloud-api outside 24h
    # optional brochure / image sent after the message (a knowledge-base document)
    attachment_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CampaignStep(Base):
    """A follow-up: "if no reply N days after the previous message, send this".
    Step 1 is the campaign's own message; follow-ups are numbered 2, 3, ..."""
    __tablename__ = "campaign_steps"
    __table_args__ = (UniqueConstraint("campaign_id", "step_no", name="uq_campaign_step"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"), index=True)
    step_no: Mapped[int] = mapped_column(Integer)
    delay_days: Mapped[int] = mapped_column(Integer, default=3)
    stop_on_reply: Mapped[bool] = mapped_column(Boolean, default=True)
    body_en: Mapped[str] = mapped_column(Text, default="")
    body_ml: Mapped[str] = mapped_column(Text, default="")
    template_name: Mapped[str] = mapped_column(String(255), default="")
    attachment_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)


class CampaignSend(Base):
    __tablename__ = "campaign_sends"
    __table_args__ = (UniqueConstraint("campaign_id", "contact_id", "step", name="uq_campaign_contact_step"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"), index=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id", ondelete="CASCADE"), index=True)
    step: Mapped[int] = mapped_column(Integer, default=1, server_default="1")  # 1 = main message
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|sent|failed|skipped
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Template(Base):
    """WhatsApp Cloud API message template (needed to message a customer outside the
    24-hour window). Created here and submitted to Meta, or synced from Meta."""
    __tablename__ = "templates"
    __table_args__ = (UniqueConstraint("name", "language", name="uq_template_name_language"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    language: Mapped[str] = mapped_column(String(10), default="en")  # Meta code: en, en_US, ml...
    body: Mapped[str] = mapped_column(Text, default="")  # with {{1}}, {{2}} placeholders
    # draft (only here) | PENDING | APPROVED | REJECTED | PAUSED | DISABLED (from Meta)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    category: Mapped[str] = mapped_column(String(20), default="MARKETING", server_default="MARKETING")
    # contact fields that fill {{1}}, {{2}}, ... e.g. ["name", "product"]
    params: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    meta_id: Mapped[str] = mapped_column(String(64), default="", server_default="")
    rejected_reason: Mapped[str] = mapped_column(String(255), default="", server_default="")
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)


class Notification(Base):
    """In-panel alert for one user (bell icon): handovers, assignments, call-backs due."""
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30), default="info")  # handover|assigned|callback|info
    title: Mapped[str] = mapped_column(String(255), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str] = mapped_column(String(255), default="")  # panel route, e.g. /inbox?c=12
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class AppSetting(Base):
    """Key/value settings editable from the control panel (overrides env defaults)."""
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
