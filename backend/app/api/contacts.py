import os
import uuid
from datetime import datetime, timezone
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, Contact
from ..security import current_user
from ..utils import normalize_phone
from ..importer import preview_columns, import_rows, FIELDS
from ..schemas import ContactCreate, ContactUpdate, ImportCommit, contact_out

router = APIRouter(prefix="/contacts", tags=["contacts"])
UPLOAD_DIR = "uploads"


@router.get("")
def list_contacts(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(current_user)],
    q: str = "",
    status: str = "",
    limit: int = Query(100, le=500),
    offset: int = 0,
):
    query = db.query(Contact)
    if q:
        like = f"%{q}%"
        query = query.filter((Contact.name.ilike(like)) | (Contact.phone.ilike(like)) | (Contact.city.ilike(like)))
    if status:
        query = query.filter(Contact.status == status)
    total = query.count()
    rows = query.order_by(Contact.id.desc()).offset(offset).limit(limit).all()
    return {"total": total, "items": [contact_out(c) for c in rows]}


@router.post("")
def create_contact(body: ContactCreate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    phone = normalize_phone(body.phone)
    if not phone:
        raise HTTPException(status_code=400, detail="Invalid phone number")
    if db.query(Contact).filter(Contact.phone == phone).first():
        raise HTTPException(status_code=400, detail="Contact with this phone already exists")
    c = Contact(**{**body.model_dump(), "phone": phone})
    db.add(c)
    db.commit()
    db.refresh(c)
    return contact_out(c)


@router.patch("/{contact_id}")
def update_contact(contact_id: int, body: ContactUpdate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    c = db.get(Contact, contact_id)
    if not c:
        raise HTTPException(status_code=404, detail="Not found")
    data = body.model_dump(exclude_unset=True)
    if "status" in data and data["status"] != c.status:
        c.status_changed_at = datetime.now(timezone.utc)
    for k, v in data.items():
        setattr(c, k, v)
    db.commit()
    return contact_out(c)


@router.delete("/{contact_id}")
def delete_contact(contact_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    c = db.get(Contact, contact_id)
    if c:
        db.delete(c)
        db.commit()
    return {"ok": True}


# ---- import ----
@router.post("/import/preview")
async def import_preview(file: UploadFile = File(...), db: Session = Depends(get_db), _: User = Depends(current_user)):
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    ext = os.path.splitext(file.filename or "")[1] or ".csv"
    path = os.path.join(UPLOAD_DIR, f"import_{uuid.uuid4().hex}{ext}")
    with open(path, "wb") as f:
        f.write(await file.read())
    try:
        info = preview_columns(path)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not read file: {e}")
    return {"path": path, "fields": FIELDS, **info}


@router.post("/import/commit")
def import_commit(body: ImportCommit, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    if not os.path.exists(body.path):
        raise HTTPException(status_code=400, detail="Upload expired, please re-upload")
    result = import_rows(db, body.path, body.mapping)
    try:
        os.remove(body.path)
    except OSError:
        pass
    return result
