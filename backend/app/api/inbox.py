from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from ..db import get_db
from ..models import User, Conversation, Message, Contact, ROLE_ADMIN
from ..security import current_user
from ..services import send_outbound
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
def assign(conv_id: int, body: AssignBody, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(current_user)]):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    conv.assigned_user_id = body.assigned_user_id
    db.commit()
    return {"ok": True, "assigned_user_id": conv.assigned_user_id}
