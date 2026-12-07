"""Reply tags for every logged-in user (Inbox / Leads need the labels and colours).
Editing them is admin-only, via PATCH /api/settings {"values": {"tags": [...]}}."""
from typing import Annotated
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import current_user
from ..settings_store import tag_defs

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("")
def list_tags(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    return tag_defs(db)
