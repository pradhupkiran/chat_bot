import os
import uuid
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from ..db import get_db
from ..models import User, Conversation, Message, Contact, Document, ROLE_ADMIN
from ..security import current_user, require_admin
from ..services import send_outbound, send_media_outbound
from ..notify import notify
from ..schemas import message_out, contact_out, SendMessageBody, AssignBody

router = APIRouter(prefix="/inbox", tags=["inbox"])


@router.get("/conversations")
def conversations(db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    q = db.query(Conversation)
    if user.role != ROLE_ADMIN:
        q = q.filter(Conversation.assigned_user_id == user.id)
    convs = q.order_by(Conversation.last_message_at.desc().nullslast()).limit(200).all()
    out = []
    for conv in convs:
        contact = db.get(Contact, conv.contact_id)
        last = (
            db.execute(select(Message).where(Message.conversation_id == conv.id)
                       .order_by(Message.created_at.desc()).limit(1)).scalars().first()
        )
        out.append({
            "id": conv.id, "ai_paused": conv.ai_paused, "assigned_user_id": conv.assigned_user_id,
            "contact": contact_out(contact) if contact else None,
            "last_message": last.body if last else "",
            "last_message_at": conv.last_message_at.isoformat() if conv.last_message_at else None,
        })
    return out


def _check_access(conv: Conversation, user: User):
    if user.role != ROLE_ADMIN and conv.assigned_user_id != user.id:
        raise HTTPException(status_code=403, detail="Not your conversation")


@router.get("/conversations/{conv_id}/messages")
def messages(conv_id: int, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    _check_access(conv, user)
    rows = db.query(Message).filter(Message.conversation_id == conv_id).order_by(Message.created_at).all()
    return {"conversation": {"id": conv.id, "ai_paused": conv.ai_paused,
                             "assigned_user_id": conv.assigned_user_id,
                             "contact": contact_out(db.get(Contact, conv.contact_id))},
            "messages": [message_out(m) for m in rows]}


@router.post("/conversations/{conv_id}/send")
def send(conv_id: int, body: SendMessageBody, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    _check_access(conv, user)
    conv.ai_paused = True  # a human is now handling this chat
    db.commit()
    msg = send_outbound(db, conv, body.text, sent_by="human")
    return message_out(msg)


OUTBOX_DIR = "uploads/outbox"


@router.get("/documents")
def sendable_documents(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    """Knowledge-base files a salesperson can send from a chat."""
    docs = db.query(Document).filter(Document.enabled.is_(True)).order_by(Document.filename).all()
    return [{"id": d.id, "filename": d.filename, "shareable": d.shareable} for d in docs]


@router.post("/conversations/{conv_id}/send-document")
def send_document(conv_id: int, body: dict, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    """Send a knowledge-base file (brochure, price list...). body: {document_id, caption?}"""
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    _check_access(conv, user)
    doc = db.get(Document, int(body.get("document_id") or 0))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    conv.ai_paused = True  # a human is now handling this chat
    db.commit()
    msg = send_media_outbound(db, conv, doc.path, doc.filename, doc.mime, (body.get("caption") or "").strip(),
                              sent_by="human", document_id=doc.id)
    return message_out(msg)


@router.post("/conversations/{conv_id}/send-file")
async def send_file(conv_id: int, file: UploadFile = File(...), caption: str = Form(""),
                    db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Upload a file from this computer and send it to the customer."""
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    _check_access(conv, user)
    os.makedirs(OUTBOX_DIR, exist_ok=True)
    name = os.path.basename(file.filename or "file")
    path = os.path.join(OUTBOX_DIR, f"{uuid.uuid4().hex}{os.path.splitext(name)[1].lower()}")
    with open(path, "wb") as f:
        f.write(await file.read())
    conv.ai_paused = True
    db.commit()
    msg = send_media_outbound(db, conv, path, name, file.content_type or "", caption.strip(), sent_by="human")
    return message_out(msg)


@router.get("/messages/{message_id}/file")
def message_file(message_id: int, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    """Download the file attached to a message (for the chat view)."""
    msg = db.get(Message, message_id)
    media = (msg.meta or {}).get("media") if msg else None
    if not media:
        raise HTTPException(status_code=404, detail="Not found")
    _check_access(db.get(Conversation, msg.conversation_id), user)
    if not os.path.exists(media.get("path", "")):
        raise HTTPException(status_code=404, detail="File no longer available")
    return FileResponse(media["path"], media_type=media.get("mime"), filename=media.get("filename"))


@router.post("/conversations/{conv_id}/pause")
def pause(conv_id: int, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    _check_access(conv, user)
    conv.ai_paused = True
    db.commit()
    return {"ai_paused": True}


@router.post("/conversations/{conv_id}/resume")
def resume(conv_id: int, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    _check_access(conv, user)
    conv.ai_paused = False
    db.commit()
    return {"ai_paused": False}


@router.post("/conversations/{conv_id}/assign")
def assign(conv_id: int, body: AssignBody, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(require_admin)]):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    previous = conv.assigned_user_id
    conv.assigned_user_id = body.assigned_user_id
    db.commit()
    if body.assigned_user_id and body.assigned_user_id != previous and body.assigned_user_id != user.id:
        contact = db.get(Contact, conv.contact_id)
        notify(db, [body.assigned_user_id], "assigned",
               f"Chat assigned to you: {contact.name or contact.phone}", f"by {user.name or user.email}",
               f"/inbox?c={conv.id}")
    return {"ok": True, "assigned_user_id": conv.assigned_user_id}
