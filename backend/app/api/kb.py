import os
import uuid
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, Document
from ..security import current_user
from ..schemas import document_out, TestQuestion
from ..scheduler.tasks import index_document, search_kb

# how long the Test box waits for the worker (first search loads the model).
# Kept under nginx proxy_read_timeout (120s) so the user sees a clear message.
KB_SEARCH_TIMEOUT_SEC = 90

router = APIRouter(prefix="/kb", tags=["knowledge-base"])
KB_DIR = "uploads/kb"


def _active_key(db: Session) -> str:
    from ..rag.embed import active_embedder
    try:
        return active_embedder(db).key
    except ValueError:
        return ""


def _out(d: Document, active_key: str) -> dict:
    out = document_out(d)
    # indexed with a different embedder than the one now selected in Settings
    out["needs_reindex"] = d.status == "indexed" and d.embed_key != active_key
    return out


@router.get("/documents")
def list_docs(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    key = _active_key(db)
    return [_out(d, key) for d in db.query(Document).order_by(Document.id.desc())]


@router.post("/reindex-all")
def reindex_all(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)],
                only_stale: bool = True):
    """Re-index documents, by default only those made with another embedder."""
    key = _active_key(db)
    docs = db.query(Document).filter(Document.status.in_(("indexed", "error"))).all()
    queued = []
    for d in docs:
        if only_stale and d.status == "indexed" and d.embed_key == key:
            continue
        d.status = "pending"
        queued.append(d.id)
    db.commit()
    for doc_id in queued:
        index_document.delay(doc_id)
    return {"queued": len(queued)}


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


@router.patch("/documents/{doc_id}/shareable")
def set_shareable(doc_id: int, shareable: bool, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    """Allow (or stop) the AI sending this file to customers who ask for it."""
    from ..whatsapp.media import guess_mime, check_sendable
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    if shareable:
        try:
            check_sendable(doc.path, doc.filename, guess_mime(doc.filename, doc.mime), "cloud")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    doc.shareable = shareable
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
    from celery.exceptions import TimeoutError as CeleryTimeout
    from ..agent.prompt import build_system, build_user
    from ..agent.reply import _parse_json, apply_safety_net
    from ..agent.language import detect_language
    from ..settings_store import llm_config, tag_defs
    from ..agent.reply import apply_tag_rules, shareable_documents, pick_attachment
    from ..llm import get_provider

    # the search runs in the worker (it owns the embedding model)
    try:
        passages = search_kb.apply_async(args=[body.question, 6]).get(timeout=KB_SEARCH_TIMEOUT_SEC)
    except CeleryTimeout:
        raise HTTPException(
            status_code=504,
            detail="The worker did not answer in time. It may be busy indexing a document "
                   "or still loading the language model - try again in a minute.",
        )
    cfg = llm_config(db)
    provider = get_provider(cfg)
    defs = tag_defs(db)
    shareable = shareable_documents(db)
    try:
        raw = provider.complete(build_system(defs), build_user({}, [], passages, body.question, list(shareable)),
                                max_tokens=800)
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"AI provider error ({cfg.get('provider', '?')}): {str(e)[:300]}. "
                   "Check the API key and model in Settings.",
        )
    data = _parse_json(raw) or {}
    tag, handover, reason = apply_tag_rules(
        data.get("tag"), bool(data.get("handover")), data.get("handover_reason", ""), defs,
    )
    # same rules + safety net as real WhatsApp chats, so the test box matches production
    return apply_safety_net(body.question, {
        "reply": (data.get("reply") or raw).strip(),
        "language": data.get("language") or detect_language(body.question),
        "tag": tag,
        "handover": handover,
        "handover_reason": reason,
        "attach": pick_attachment(data.get("attach"), shareable),
        "passages": passages,
    })
