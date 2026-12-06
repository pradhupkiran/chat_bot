from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import require_admin, hash_password
from ..schemas import UserCreate, UserUpdate, user_out

router = APIRouter(prefix="/users", tags=["users"])


@router.get("")
def list_users(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(require_admin)]):
    return [user_out(u) for u in db.query(User).order_by(User.id)]


@router.post("")
def create_user(body: UserCreate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(require_admin)]):
    if db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email already exists")
    u = User(
        email=body.email.lower(), name=body.name, phone=body.phone,
        role=body.role, password_hash=hash_password(body.password),
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return user_out(u)


@router.patch("/{user_id}")
def update_user(user_id: int, body: UserUpdate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(require_admin)]):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="Not found")
    if body.name is not None:
        u.name = body.name
    if body.phone is not None:
        u.phone = body.phone
    if body.role is not None:
        u.role = body.role
    if body.active is not None:
        u.active = body.active
    if body.password:
        u.password_hash = hash_password(body.password)
    db.commit()
    return user_out(u)


@router.delete("/{user_id}")
def delete_user(user_id: int, db: Annotated[Session, Depends(get_db)], admin: Annotated[User, Depends(require_admin)]):
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot delete yourself")
    u = db.get(User, user_id)
    if u:
        db.delete(u)
        db.commit()
    return {"ok": True}
