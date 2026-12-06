import hmac
import hashlib
from fastapi import APIRouter, Request, Response, Header, HTTPException, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..config import settings
from ..services import record_inbound
from ..utils import normalize_phone
from ..scheduler.tasks import process_incoming

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


# ---------------- Meta Cloud API ----------------
@router.get("/meta")
def meta_verify(request: Request):
    params = request.query_params
    if params.get("hub.mode") == "subscribe" and params.get("hub.verify_token") == settings.meta_verify_token:
        return Response(content=params.get("hub.challenge", ""), media_type="text/plain")
    raise HTTPException(status_code=403, detail="verification failed")


@router.post("/meta")
async def meta_receive(request: Request, db: Session = Depends(get_db),
                       x_hub_signature_256: str | None = Header(default=None)):
    raw = await request.body()
    # verify signature if an app secret is configured
    if settings.meta_app_secret:
        expected = "sha256=" + hmac.new(
            settings.meta_app_secret.encode(), raw, hashlib.sha256
        ).hexdigest()
        if not x_hub_signature_256 or not hmac.compare_digest(expected, x_hub_signature_256):
            raise HTTPException(status_code=403, detail="bad signature")

    data = await request.json()
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            contacts = {c["wa_id"]: c.get("profile", {}).get("name", "")
                        for c in value.get("contacts", [])}
            for m in value.get("messages", []):
                if m.get("type") != "text":
                    continue
                wa_from = m.get("from", "")
                phone = normalize_phone(wa_from)
                if not phone:
                    continue
                text = m.get("text", {}).get("body", "")
                msg = record_inbound(db, phone, text, m.get("id", ""), contacts.get(wa_from, ""))
                process_incoming.delay(msg.id)
    return {"received": True}


# ---------------- QR bridge (wa-bridge node service) ----------------
@router.post("/bridge")
async def bridge_receive(request: Request, db: Session = Depends(get_db),
                         x_bridge_token: str | None = Header(default=None)):
    if x_bridge_token != settings.wa_bridge_token:
        raise HTTPException(status_code=403, detail="bad bridge token")
    data = await request.json()
    phone = normalize_phone(data.get("from", ""))
    text = data.get("text", "")
    if not phone or not text:
        return {"skipped": True}
    msg = record_inbound(db, phone, text, data.get("id", ""), data.get("name", ""))
    process_incoming.delay(msg.id)
    return {"received": True}
