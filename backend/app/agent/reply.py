"""Core AI reply logic: retrieve KB → prompt LLM → parse tag + handover."""
from __future__ import annotations
import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Contact, Conversation, Message, Document
from ..settings_store import llm_config, tag_defs
from ..llm import get_provider
from ..rag.retrieve import search
from .prompt import build_system, build_user
from .language import detect_language

# Keyword safety-net for handover, in case the model misses it.
# Plain price questions ("price?", "വില?") are NOT here on purpose: the AI answers
# those from the price list. Only negotiation / demo / human / complaint words are.
_HANDOVER_HINTS = [
    "demo", "discount", "negotiat", "best price", "last price", "final price",
    "reduce", "less price", "kuraykk", "kurakk",            # Manglish: reduce
    "human", "agent", "salesman", "call me", "talk to",
    "complaint", "refund", "not working", "problem",
    "ഡെമോ", "കിഴിവ്", "കുറയ്ക്ക", "വിളിക്ക", "പരാതി",
]


def apply_safety_net(incoming: str, result: dict) -> dict:
    """Force handover when the customer's own words clearly ask for it."""
    low = (incoming or "").lower()
    if any(h in low for h in _HANDOVER_HINTS):
        result["handover"] = True
        result["handover_reason"] = result.get("handover_reason") or "matched handover keyword"
    return result


def apply_tag_rules(tag, handover: bool, reason: str, defs: list[dict]) -> tuple[str, bool, str]:
    """Keep only known tags; a tag marked "hand over" in Settings forces a handover."""
    by_name = {t["name"]: t for t in defs}
    if tag not in by_name:
        return "", handover, reason
    if by_name[tag].get("handover") and not handover:
        handover = True
        reason = reason or f"tagged {by_name[tag].get('label') or tag}"
    return tag, handover, reason


def shareable_documents(db: Session) -> dict[str, Document]:
    """Files the AI may send: enabled + marked shareable on the Knowledge Base page."""
    docs = db.query(Document).filter(Document.shareable.is_(True), Document.enabled.is_(True)).all()
    return {d.filename: d for d in docs}


def pick_attachment(attach, shareable: dict) -> str:
    """The AI's "attach" value, only if it names a shareable file (case-insensitive)."""
    name = (attach or "").strip() if isinstance(attach, str) else ""
    if not name:
        return ""
    if name in shareable:
        return name
    lower = {k.lower(): k for k in shareable}
    return lower.get(name.lower(), "")


def _parse_json(text: str) -> dict | None:
    if not text:
        return None
    text = text.strip()
    text = re.sub(r"^```(json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def _history(db: Session, conversation_id: int) -> list[dict]:
    rows = (
        db.execute(
            select(Message.direction, Message.body)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(20)
        ).all()
    )
    return [{"direction": d, "body": b} for d, b in reversed(rows)]


def generate_reply(db: Session, conversation: Conversation, incoming: str) -> dict:
    """Returns {reply, language, tag, handover, handover_reason, passages}."""
    contact = db.get(Contact, conversation.contact_id)
    cprofile = {
        "name": contact.name, "shop_type": contact.shop_type, "city": contact.city,
        "product": contact.product, "status": contact.status,
    } if contact else {}

    passages = search(db, incoming, k=6)
    history = _history(db, conversation.id)

    cfg = llm_config(db)
    provider = get_provider(cfg)
    defs = tag_defs(db)
    system = build_system(defs)
    shareable = shareable_documents(db)
    user = build_user(cprofile, history, passages, incoming, list(shareable))

    raw = provider.complete(system, user, max_tokens=800)
    data = _parse_json(raw) or {}

    lang = data.get("language") or detect_language(incoming)
    tag, handover, reason = apply_tag_rules(
        data.get("tag"), bool(data.get("handover")), (data.get("handover_reason") or "").strip(), defs,
    )
    reply = (data.get("reply") or "").strip()

    # safety nets
    if not reply:
        reply = (
            "ഒരു നിമിഷം, ഞങ്ങളുടെ ടീം അംഗം ഉടൻ ബന്ധപ്പെടും. 🙏"
            if lang == "ml"
            else "One moment — a team member will get back to you shortly. 🙏"
        )
        handover = True
        reason = reason or "empty model reply"
    return apply_safety_net(incoming, {
        "reply": reply,
        "language": lang,
        "tag": tag,
        "handover": handover,
        "handover_reason": reason,
        "attach": pick_attachment(data.get("attach"), shareable),
        "passages": passages,
    })
