"""Templates page: WhatsApp Cloud API message templates."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, Template
from ..security import current_user
from ..settings_store import wa_config
from ..templates import (
    CATEGORIES, NAME_RE, PARAM_FIELDS, check_placeholders, placeholder_count, submit_to_meta, sync_from_meta,
)

router = APIRouter(prefix="/templates", tags=["templates"])


class TemplateIn(BaseModel):
    name: str
    language: str = "en"
    body: str = ""
    category: str = "MARKETING"
    params: list[str] = []


def _out(t: Template) -> dict:
    return {"id": t.id, "name": t.name, "language": t.language, "body": t.body, "status": t.status,
            "category": t.category, "params": t.params or [], "meta_id": t.meta_id,
            "rejected_reason": t.rejected_reason, "placeholders": placeholder_count(t.body)}


def _validate(body: TemplateIn) -> TemplateIn:
    body.name = body.name.strip().lower()
    body.language = body.language.strip() or "en"
    if not NAME_RE.match(body.name):
        raise HTTPException(status_code=400, detail="Name: only lowercase letters, numbers and _ (Meta's rule)")
    if body.category not in CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Category must be one of {CATEGORIES}")
    if not body.body.strip():
        raise HTTPException(status_code=400, detail="The message text is required")
    if len(body.body) > 1024:
        raise HTTPException(status_code=400, detail="Meta allows at most 1024 characters")
    try:
        check_placeholders(body.body)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    bad = [p for p in body.params if p not in PARAM_FIELDS]
    if bad:
        raise HTTPException(status_code=400, detail=f"Unknown field(s): {', '.join(bad)}")
    return body


@router.get("")
def list_templates(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    return [_out(t) for t in db.query(Template).order_by(Template.name, Template.language)]


@router.get("/fields")
def fields(_: Annotated[User, Depends(current_user)]):
    return {"fields": PARAM_FIELDS, "categories": CATEGORIES}


@router.post("")
def create_template(body: TemplateIn, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    body = _validate(body)
    if db.query(Template).filter(Template.name == body.name, Template.language == body.language).first():
        raise HTTPException(status_code=400, detail="A template with this name and language already exists")
    t = Template(**body.model_dump(), status="draft")
    db.add(t)
    db.commit()
    db.refresh(t)
    return _out(t)


@router.patch("/{template_id}")
def update_template(template_id: int, body: TemplateIn, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    t = db.get(Template, template_id)
    if not t:
        raise HTTPException(status_code=404, detail="Not found")
    body = _validate(body)
    if t.status != "draft" and (body.body != t.body or body.name != t.name or body.language != t.language):
        # Meta has its own copy; only the field mapping can change here
        raise HTTPException(status_code=400, detail="Submitted templates can't be reworded here - "
                                                    "edit them in Meta, then Sync. You can still change the fields.")
    for k, v in body.model_dump().items():
        setattr(t, k, v)
    db.commit()
    return _out(t)


@router.delete("/{template_id}")
def delete_template(template_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    t = db.get(Template, template_id)
    if t:
        db.delete(t)
        db.commit()
    return {"ok": True, "note": "Removed from this list only; it stays in your Meta account."}


@router.post("/sync")
def sync(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    try:
        return sync_from_meta(db, wa_config(db))
    except Exception as e:  # missing settings, network or Meta errors
        raise HTTPException(status_code=400, detail=str(e)[:300])


@router.post("/{template_id}/submit")
def submit(template_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    t = db.get(Template, template_id)
    if not t:
        raise HTTPException(status_code=404, detail="Not found")
    if t.status != "draft":
        raise HTTPException(status_code=400, detail=f"Already submitted (status {t.status})")
    try:
        return _out(submit_to_meta(db, t, wa_config(db)))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)[:300])
