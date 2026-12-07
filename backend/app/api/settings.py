from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, DEFAULT_TAG_DEFS, BUILTIN_TAGS, TAG_COLORS
from ..security import current_user, require_admin
from ..settings_store import (
    set_setting, clear_setting, key_source, mask, llm_config, wa_config, embed_config,
    extract_config, get_setting, tag_defs, SECRET_KEYS,
)
from ..config import settings as env
from ..schemas import SettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])

ALLOWED = {
    "llm_provider", "llm_model", "anthropic_api_key", "gemini_api_key", "openai_api_key",
    "wa_provider", "meta_phone_number_id", "meta_waba_id", "meta_access_token", "tags",
    "embed_provider", "embed_model", "embed_dimensions", "embed_base_url", "custom_embed_api_key",
    "extract_provider", "extract_model", "extract_mode",
}
CHOICES = {
    "embed_provider": {"local", "gemini", "openai", "custom"},
    "extract_provider": {"local", "gemini", "claude", "openai"},
    "extract_mode": {"auto", "always"},
}


def _clean_tags(v) -> list[dict]:
    """Validate the reply-tag list from the Settings tag editor."""
    import re
    if not isinstance(v, list) or not v:
        raise HTTPException(status_code=400, detail="tags must be a non-empty list")
    if len(v) > 30:
        raise HTTPException(status_code=400, detail="At most 30 tags")
    def text(x, limit: int) -> str:
        # drop broken characters (lone surrogates) that could not be sent back as JSON later
        return str(x or "").encode("utf-8", "ignore").decode("utf-8").strip()[:limit]

    out, names = [], set()
    for item in v:
        if not isinstance(item, dict):
            raise HTTPException(status_code=400, detail="Each tag must be an object")
        label = text(item.get("label"), 60)
        name = str(item.get("name") or "").strip().lower()
        if not name:  # new tag: make a name from the label
            ascii_label = "".join(ch for ch in label.lower() if ch.isascii())
            name = re.sub(r"[^a-z0-9]+", "_", ascii_label).strip("_")
        if not name:
            raise HTTPException(status_code=400, detail=f"Tag '{label}': add a few English letters to the label "
                                                        "(they become the tag's internal name)")
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,38}", name):
            raise HTTPException(status_code=400, detail=f"Tag name '{name or label}' must be 2-39 letters, digits or _ (start with a letter)")
        if name in names:
            raise HTTPException(status_code=400, detail=f"Duplicate tag '{name}'")
        names.add(name)
        color = item.get("color") if item.get("color") in TAG_COLORS else "slate"
        out.append({
            "name": name, "label": label or name.replace("_", " ").capitalize(), "color": color,
            "description": text(item.get("description"), 200),
            "hot": bool(item.get("hot")), "handover": bool(item.get("handover")),
        })
    missing = [t for t in BUILTIN_TAGS if t not in names]
    if missing:
        raise HTTPException(status_code=400, detail=f"Built-in tags can't be removed: {', '.join(missing)}")
    return out


def _clean(k: str, v):
    """Validate one setting from the panel; raises 400 on bad input."""
    if k == "tags":
        return _clean_tags(v)
    if k in CHOICES and v not in CHOICES[k]:
        raise HTTPException(status_code=400, detail=f"{k} must be one of {sorted(CHOICES[k])}")
    if k == "embed_dimensions":
        if v in (None, "", 0, "0"):
            return None
        try:
            n = int(v)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Embedding size must be a whole number")
        if not 32 <= n <= 8192:
            raise HTTPException(status_code=400, detail="Embedding size must be between 32 and 8192")
        return n
    if k == "embed_base_url" and v and not str(v).startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Server URL must start with http:// or https://")
    if isinstance(v, str):
        return v.strip()
    return v
PROVIDER_KEY = {"claude": "anthropic_api_key", "gemini": "gemini_api_key", "openai": "openai_api_key"}


def _key_status(db: Session) -> dict:
    llm = llm_config(db)
    wa = wa_config(db)
    values = {**{k: llm[k] for k in PROVIDER_KEY.values()}, "meta_access_token": wa["meta_access_token"],
              "custom_embed_api_key": get_setting(db, "custom_embed_api_key", "")}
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
        "meta_waba_id": wa["meta_waba_id"],
        "tags": tag_defs(db),
        "default_tags": DEFAULT_TAG_DEFS,
        "tag_colors": TAG_COLORS,
        "timezone": env.timezone,
        "kb": _kb_settings(db),
    }


def _kb_settings(db: Session) -> dict:
    from ..models import Document
    from ..rag.embed import get_embedder, DEFAULT_MODELS as EMBED_DEFAULTS
    from ..rag.extract import DEFAULT_MODELS as EXTRACT_DEFAULTS
    emb_cfg = embed_config(db)
    ext_cfg = extract_config(db)
    try:
        emb = get_embedder(emb_cfg)
        active = {"key": emb.key, "label": emb.label}
    except ValueError as e:
        active = {"key": "", "label": str(e)}
    stale = (
        db.query(Document)
        .filter(Document.status == "indexed", Document.embed_key != active["key"])
        .count()
    )
    return {
        "embed_provider": emb_cfg["provider"],
        "embed_model": emb_cfg["model"] or "",
        "embed_dimensions": emb_cfg["dimensions"],
        "embed_base_url": emb_cfg["base_url"] or "",
        "embed_defaults": EMBED_DEFAULTS,
        "active_embedder": active,
        "documents_to_reindex": stale,
        "extract_provider": ext_cfg["provider"],
        "extract_model": ext_cfg["model"] or "",
        "extract_mode": ext_cfg["mode"],
        "extract_defaults": EXTRACT_DEFAULTS,
    }


@router.patch("")
def update_settings(body: SettingsUpdate, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(require_admin)]):
    for k, v in body.values.items():
        if k not in ALLOWED:
            continue
        if k in SECRET_KEYS and (v is None or str(v).strip() == ""):
            continue  # blank = keep current key
        set_setting(db, k, _clean(k, v))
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


@router.post("/embed/test")
def test_embeddings(_: Annotated[User, Depends(require_admin)]):
    """Embed one sentence with the saved embedding settings. Runs in the worker,
    which owns the local model (first local run may download it)."""
    from celery.exceptions import TimeoutError as CeleryTimeout
    from ..scheduler.tasks import test_embedder
    try:
        return test_embedder.apply_async().get(timeout=90)
    except CeleryTimeout:
        return {"ok": False, "error": "The worker did not answer in 90 s. It may be busy, or still "
                                      "downloading the local model; try again in a few minutes."}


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
