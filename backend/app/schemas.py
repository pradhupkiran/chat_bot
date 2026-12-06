"""Request bodies (pydantic) and ORM->dict serializers."""
from datetime import date
from pydantic import BaseModel


# ---------- request bodies ----------
class UserCreate(BaseModel):
    email: str
    name: str = ""
    password: str
    role: str = "sales"
    phone: str = ""


class UserUpdate(BaseModel):
    name: str | None = None
    password: str | None = None
    role: str | None = None
    phone: str | None = None
    active: bool | None = None


class ContactCreate(BaseModel):
    name: str = ""
    phone: str
    shop_type: str = ""
    city: str = ""
    product: str = ""
    last_purchase_date: date | None = None
    branches: int = 1
    status: str = "new_lead"


class ContactUpdate(BaseModel):
    name: str | None = None
    shop_type: str | None = None
    city: str | None = None
    product: str | None = None
    last_purchase_date: date | None = None
    branches: int | None = None
    status: str | None = None
    opted_out: bool | None = None


class ImportCommit(BaseModel):
    path: str
    mapping: dict[str, str]


class GroupCreate(BaseModel):
    name: str
    kind: str = "static"           # static | smart
    rule: dict = {}
    contact_ids: list[int] = []    # for static


class CampaignCreate(BaseModel):
    name: str
    group_id: int
    trigger_type: str = "one_off_date"
    trigger: dict = {}
    body_en: str = ""
    body_ml: str = ""
    template_name: str = ""
    active: bool = True


class SendMessageBody(BaseModel):
    text: str


class AssignBody(BaseModel):
    assigned_user_id: int | None = None


class LeadUpdate(BaseModel):
    status: str | None = None
    assigned_user_id: int | None = None
    note: str | None = None
    callback_date: date | None = None


class TestQuestion(BaseModel):
    question: str


class SettingsUpdate(BaseModel):
    values: dict  # arbitrary key -> value (llm_provider, llm_model, api keys, wa_provider, tags)


# ---------- serializers ----------
def user_out(u):
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role,
            "phone": u.phone, "active": u.active}


def contact_out(c):
    return {
        "id": c.id, "name": c.name, "phone": c.phone, "shop_type": c.shop_type,
        "city": c.city, "product": c.product,
        "last_purchase_date": c.last_purchase_date.isoformat() if c.last_purchase_date else None,
        "branches": c.branches, "status": c.status, "opted_out": c.opted_out,
        "custom": c.custom or {},
    }


def group_out(g):
    return {"id": g.id, "name": g.name, "kind": g.kind, "rule": g.rule or {}}


def document_out(d):
    return {"id": d.id, "filename": d.filename, "mime": d.mime, "enabled": d.enabled,
            "status": d.status, "chunk_count": d.chunk_count, "error": d.error}


def campaign_out(c):
    return {"id": c.id, "name": c.name, "group_id": c.group_id,
            "trigger_type": c.trigger_type, "trigger": c.trigger or {},
            "body_en": c.body_en, "body_ml": c.body_ml,
            "template_name": c.template_name, "active": c.active}


def message_out(m):
    return {"id": m.id, "conversation_id": m.conversation_id, "direction": m.direction,
            "body": m.body, "tag": m.tag, "sent_by": m.sent_by, "status": m.status,
            "created_at": m.created_at.isoformat() if m.created_at else None}


def lead_out(l, contact=None):
    d = {"id": l.id, "contact_id": l.contact_id, "conversation_id": l.conversation_id,
         "tag": l.tag, "status": l.status, "assigned_user_id": l.assigned_user_id,
         "reason": l.reason, "note": l.note,
         "callback_date": l.callback_date.isoformat() if l.callback_date else None,
         "created_at": l.created_at.isoformat() if l.created_at else None}
    if contact is not None:
        d["contact"] = contact_out(contact)
    return d
