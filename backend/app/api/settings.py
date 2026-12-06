from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, DEFAULT_TAGS
from ..security import current_user, require_admin
from ..settings_store import (
    set_setting, clear_setting, key_source, mask, llm_config, wa_config, tags, SECRET_KEYS,
)
from ..config import settings as env
from ..schemas import SettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])

ALLOWED = {
    "llm_provider", "llm_model", "anthropic_api_key", "gemini_api_key", "openai_api_key",
    "wa_provider", "meta_phone_number_id", "meta_access_token", "tags",
}
PROVIDER_KEY = {"claude": "anthropic_api_key", "gemini": "gemini_api_key", "openai": "openai_api_key"}


def _key_status(db: Session) -> dict:
    llm = llm_config(db)
    wa = wa_config(db)
    values = {**{k: llm[k] for k in PROVIDER_KEY.values()}, "meta_access_token": wa["meta_access_token"]}
    return {
        k: {"set": bool(v), "masked": mask(v or ""), "source": key_source(db, k)}
        for k, v in values.items()
    }


@router.get("")
def get_settings(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    llm = llm_config(db)
    wa = wa_config(db)
    return {
        "llm_provider": llm["provider"],
        "llm_model": llm["model"],
        "keys": _key_status(db),   # only set/masked/source — never the real value
        "wa_provider": wa["provider"],
        "meta_phone_number_id": wa["meta_phone_number_id"],
        "tags": tags(db),
        "default_tags": DEFAULT_TAGS,
        "timezone": env.timezone,
    }


@router.patch("")
def update_settings(body: SettingsUpdate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(require_admin)]):
    for k, v in body.values.items():
        if k not in ALLOWED:
            continue
        if k in SECRET_KEYS and (v is None or str(v).strip() == ""):
            continue  # blank = keep current key
        set_setting(db, k, v)
    return {"ok": True, "keys": _key_status(db)}


@router.delete("/keys/{key}")
def clear_key(key: str, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(require_admin)]):
    """Remove a key saved from the panel (falls back to .env if one is set there)."""
    if key not in SECRET_KEYS:
        raise HTTPException(status_code=400, detail="Unknown key")
    clear_setting(db, key)
    return {"ok": True, "keys": _key_status(db)}


@router.get("/llm/models")
def list_models(provider: str, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(require_admin)]):
    """Ask the provider which chat models the saved key can use."""
    cfg = llm_config(db)
    key = cfg.get(PROVIDER_KEY.get(provider, ""), "")
    if not key:
        return {"ok": False, "models": [], "error": f"Save an API key for {provider} first."}
    try:
        if provider == "gemini":
            import google.generativeai as genai
            genai.configure(api_key=key)
            models = [
                m.name.removeprefix("models/") for m in genai.list_models()
                if "generateContent" in m.supported_generation_methods
                and m.name.startswith("models/gemini")
                and not any(x in m.name for x in ("tts", "image", "embedding", "robotics", "computer-use", "transcribe", "banana"))
            ]
        elif provider == "claude":
            import anthropic
            models = [m.id for m in anthropic.Anthropic(api_key=key).models.list(limit=100)]
        elif provider == "openai":
            from openai import OpenAI
            models = sorted(
                m.id for m in OpenAI(api_key=key).models.list()
                if m.id.startswith(("gpt-", "o1", "o3", "o4", "chatgpt"))
                and not any(x in m.id for x in ("audio", "realtime", "tts", "transcribe", "image", "search"))
            )
        else:
            return {"ok": False, "models": [], "error": "Unknown provider"}
        return {"ok": True, "models": models}
    except Exception as e:
        return {"ok": False, "models": [], "error": str(e)[:300]}


@router.post("/llm/test")
def test_llm(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(require_admin)]):
    """Send a tiny prompt with the saved provider/model/key to check it works."""
    from ..llm import get_provider
    cfg = llm_config(db)
    if not cfg.get(PROVIDER_KEY.get(cfg["provider"], ""), ""):
        return {"ok": False, "error": f"No API key saved for {cfg['provider']}."}
    try:
        reply = get_provider(cfg).complete("You are a connection test.", "Reply with just: OK", max_tokens=20)
        return {"ok": True, "provider": cfg["provider"], "model": cfg["model"], "reply": reply[:100]}
    except Exception as e:
        return {"ok": False, "provider": cfg["provider"], "model": cfg["model"], "error": str(e)[:300]}


# ---- WhatsApp QR bridge control (QR mode) ----
@router.get("/wa/status")
def wa_status(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]):
    from ..whatsapp.web_bridge import WebBridgeProvider
    try:
        return WebBridgeProvider(wa_config(db)).status()
    except Exception as e:
        return {"connected": False, "error": str(e)[:200]}


@router.get("/wa/qr")
def wa_qr(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(require_admin)]):
    from ..whatsapp.web_bridge import WebBridgeProvider
    try:
        return WebBridgeProvider(wa_config(db)).qr()
    except Exception as e:
        return {"qr": None, "error": str(e)[:200]}


@router.post("/wa/logout")
def wa_logout(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(require_admin)]):
    from ..whatsapp.web_bridge import WebBridgeProvider
    try:
        return WebBridgeProvider(wa_config(db)).logout()
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}
