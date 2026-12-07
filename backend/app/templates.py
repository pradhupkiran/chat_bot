"""WhatsApp Cloud API message templates: placeholders, Meta sync and submission."""
from __future__ import annotations

import re

import httpx
from sqlalchemy.orm import Session

from .models import Contact, Template

GRAPH = "https://graph.facebook.com/v21.0"

# contact fields a template placeholder can be filled from
PARAM_FIELDS = ["name", "product", "city", "shop_type", "phone", "last_purchase_date"]
SAMPLE = {"name": "Ravi", "product": "POS System", "city": "Kochi", "shop_type": "Grocery",
          "phone": "+919847000001", "last_purchase_date": "2025-12-01"}
CATEGORIES = ["MARKETING", "UTILITY"]
NAME_RE = re.compile(r"^[a-z0-9_]{1,512}$")


def placeholder_count(body: str) -> int:
    """Highest {{n}} used in the body (Meta numbers them 1, 2, 3...)."""
    nums = [int(n) for n in re.findall(r"{{\s*(\d+)\s*}}", body or "")]
    return max(nums) if nums else 0


def check_placeholders(body: str) -> None:
    nums = sorted({int(n) for n in re.findall(r"{{\s*(\d+)\s*}}", body or "")})
    if nums and nums != list(range(1, len(nums) + 1)):
        raise ValueError("Placeholders must be numbered {{1}}, {{2}}, {{3}}... with none skipped")


def field_value(contact: Contact, field: str) -> str:
    v = getattr(contact, field, "") if field in PARAM_FIELDS else ""
    return "" if v is None else str(v)


def template_params(tpl: Template, contact: Contact) -> list[str]:
    """Values for {{1}}..{{n}}, from the fields chosen on the Templates page.
    Empty values become "-" because Meta rejects empty parameters."""
    fields = list(tpl.params or [])
    n = placeholder_count(tpl.body)
    fields += ["name"] * max(0, n - len(fields))
    return [field_value(contact, f) or "-" for f in fields[:n]]


def pick_template(db: Session, name: str, prefer_ml: bool = False) -> Template | None:
    rows = db.query(Template).filter(Template.name == name).all()
    if not rows:
        return None
    approved = [t for t in rows if t.status.upper() == "APPROVED"] or rows
    if prefer_ml:
        ml = [t for t in approved if t.language.startswith("ml")]
        if ml:
            return ml[0]
    en = [t for t in approved if t.language.startswith("en")]
    return (en or approved)[0]


def _need(cfg: dict) -> tuple[str, str]:
    waba, token = cfg.get("meta_waba_id"), cfg.get("meta_access_token")
    if not waba or not token:
        raise ValueError("Set the WhatsApp Business Account ID (Settings → WhatsApp) and the Meta access token first")
    return waba, token


def _graph_error(r: httpx.Response) -> str:
    try:
        err = r.json().get("error", {})
        return err.get("error_user_msg") or err.get("message") or r.text
    except ValueError:
        return r.text


def sync_from_meta(db: Session, cfg: dict) -> dict:
    """Pull every template (and its approval status) from Meta into the local list."""
    waba, token = _need(cfg)
    url = f"{GRAPH}/{waba}/message_templates"
    params = {"fields": "id,name,language,status,category,components,rejected_reason", "limit": 100}
    seen = created = 0
    while url:
        r = httpx.get(url, params=params, headers={"Authorization": f"Bearer {token}"}, timeout=30)
        if r.status_code >= 400:
            raise ValueError(f"Meta: {_graph_error(r)}")
        data = r.json()
        for t in data.get("data", []):
            body = next((c.get("text", "") for c in t.get("components", []) if c.get("type") == "BODY"), "")
            row = db.query(Template).filter(Template.name == t["name"], Template.language == t["language"]).one_or_none()
            if row is None:
                row = Template(name=t["name"], language=t["language"], params=[])
                db.add(row)
                created += 1
            row.body = body
            row.status = t.get("status", "")
            row.category = t.get("category", row.category or "MARKETING")
            row.meta_id = str(t.get("id", ""))
            row.rejected_reason = (t.get("rejected_reason") or "")[:255] if t.get("rejected_reason") not in (None, "NONE") else ""
            seen += 1
        url = (data.get("paging") or {}).get("next")
        params = None  # the "next" link already has them
    db.commit()
    return {"synced": seen, "new": created}


def submit_to_meta(db: Session, tpl: Template, cfg: dict) -> Template:
    """Send a draft to Meta for approval (status becomes PENDING)."""
    waba, token = _need(cfg)
    check_placeholders(tpl.body)
    n = placeholder_count(tpl.body)
    fields = (list(tpl.params or []) + ["name"] * n)[:n]
    body = {"type": "BODY", "text": tpl.body}
    if n:
        body["example"] = {"body_text": [[SAMPLE.get(f, "sample") for f in fields]]}
    payload = {"name": tpl.name, "language": tpl.language, "category": tpl.category, "components": [body]}
    r = httpx.post(f"{GRAPH}/{waba}/message_templates", json=payload,
                   headers={"Authorization": f"Bearer {token}"}, timeout=30)
    if r.status_code >= 400:
        raise ValueError(f"Meta: {_graph_error(r)}")
    data = r.json()
    tpl.meta_id = str(data.get("id", ""))
    tpl.status = data.get("status", "PENDING")
    tpl.category = data.get("category", tpl.category)
    db.commit()
    return tpl
