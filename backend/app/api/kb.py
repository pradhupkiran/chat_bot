import os
import uuid
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, Document
from ..security import current_user
from ..schemas import document_out, TestQuestion
from ..scheduler.tasks import index_document

router = APIRouter(prefix="/kb", tags=["knowledge-base"])
KB_DIR = "uploads/kb"


@router.get("/documents")
def list_docs(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    return [document_out(d) for d in db.query(Document).order_by(Document.id.desc())]


@router.post("/documents")
async def upload_doc(file: UploadFile = File(...), db: Session = Depends(get_db), _: User = Depends(current_user)):
    os.makedirs(KB_DIR, exist_ok=True)
    ext = os.path.splitext(file.filename or "")[1]
    path = os.path.join(KB_DIR, f"{uuid.uuid4().hex}{ext}")
    with open(path, "wb") as f:
        f.write(await file.read())
    doc = Document(filename=file.filename or os.path.basename(path), path=path,
                   mime=file.content_type or "", status="pending")
    db.add(doc)
    db.commit()
    db.refresh(doc)
    index_document.delay(doc.id)  # index in the worker
    return document_out(doc)


@router.post("/documents/{doc_id}/reindex")
def reindex(doc_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    doc.status = "pending"
    db.commit()
    index_document.delay(doc.id)
    return document_out(doc)


@router.patch("/documents/{doc_id}/enabled")
def toggle(doc_id: int, enabled: bool, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    doc.enabled = enabled
    db.commit()
    return document_out(doc)


@router.delete("/documents/{doc_id}")
def delete_doc(doc_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    doc = db.get(Document, doc_id)
    if doc:
        try:
            os.remove(doc.path)
        except OSError:
            pass
        db.delete(doc)
        db.commit()
    return {"ok": True}


@router.post("/test")
def test_question(body: TestQuestion, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    """Ask a question against the knowledge base and see the answer + sources used."""
    from ..rag.retrieve import search
    from ..agent.prompt import build_system, build_user
    from ..agent.reply import _parse_json, apply_safety_net
    from ..agent.language import detect_language
    from ..settings_store import llm_config
    from ..llm import get_provider

    passages = search(db, body.question, k=6)
    cfg = llm_config(db)
    provider = get_provider(cfg)
    raw = provider.complete(build_system(), build_user({}, [], passages, body.question), max_tokens=800)
    data = _parse_json(raw) or {}
    # same safety net as real WhatsApp chats, so the test box matches production
    return apply_safety_net(body.question, {
        "reply": (data.get("reply") or raw).strip(),
        "language": data.get("language") or detect_language(body.question),
        "tag": data.get("tag", ""),
        "handover": bool(data.get("handover")),
        "handover_reason": data.get("handover_reason", ""),
        "passages": passages,
    })
