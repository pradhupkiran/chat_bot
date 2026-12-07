from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, Group, GroupMember, Contact
from ..security import current_user
from ..groups import resolve
from ..schemas import GroupCreate, group_out, contact_out

router = APIRouter(prefix="/groups", tags=["groups"])


def _count(db: Session, g: Group) -> int:
    if g.kind == "smart":
        return resolve(db, g.rule).count()
    return db.query(GroupMember).filter(GroupMember.group_id == g.id).count()


@router.get("")
def list_groups(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    out = []
    for g in db.query(Group).order_by(Group.id):
        d = group_out(g)
        d["count"] = _count(db, g)
        out.append(d)
    return out


@router.post("")
def create_group(body: GroupCreate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    g = Group(name=body.name, kind=body.kind, rule=body.rule or {})
    db.add(g)
    db.commit()
    db.refresh(g)
    if body.kind == "static" and body.contact_ids:
        for cid in body.contact_ids:
            db.add(GroupMember(group_id=g.id, contact_id=cid))
        db.commit()
    d = group_out(g)
    d["count"] = _count(db, g)
    return d


@router.get("/{group_id}/contacts")
def group_contacts(group_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    g = db.get(Group, group_id)
    if not g:
        raise HTTPException(status_code=404, detail="Not found")
    if g.kind == "smart":
        rows = resolve(db, g.rule).limit(500).all()
    else:
        ids = [m.contact_id for m in db.query(GroupMember).filter(GroupMember.group_id == g.id)]
        rows = db.query(Contact).filter(Contact.id.in_(ids)).all() if ids else []
    return [contact_out(c) for c in rows]


@router.post("/{group_id}/members")
def add_members(group_id: int, contact_ids: list[int], db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    g = db.get(Group, group_id)
    if not g or g.kind != "static":
        raise HTTPException(status_code=400, detail="Can only add members to a static group")
    existing = {m.contact_id for m in db.query(GroupMember).filter(GroupMember.group_id == group_id)}
    valid = {cid for (cid,) in db.query(Contact.id).filter(Contact.id.in_(contact_ids))} if contact_ids else set()
    added = 0
    for cid in valid - existing:
        db.add(GroupMember(group_id=group_id, contact_id=cid))
        added += 1
    db.commit()
    return {"ok": True, "added": added, "count": _count(db, g)}


@router.post("/{group_id}/members/remove")
def remove_members(group_id: int, contact_ids: list[int], db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    g = db.get(Group, group_id)
    if not g or g.kind != "static":
        raise HTTPException(status_code=400, detail="Can only remove members from a static group")
    if contact_ids:
        db.query(GroupMember).filter(
            GroupMember.group_id == group_id, GroupMember.contact_id.in_(contact_ids)
        ).delete(synchronize_session=False)
        db.commit()
    return {"ok": True, "count": _count(db, g)}


@router.delete("/{group_id}")
def delete_group(group_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    g = db.get(Group, group_id)
    if g:
        db.delete(g)
        db.commit()
    return {"ok": True}
