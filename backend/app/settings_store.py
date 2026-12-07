"""Runtime settings that can be changed from the control panel.

Values live in the app_settings table and fall back to env defaults (config.py).
API keys entered by an admin in the panel are stored ENCRYPTED (Fernet, key
derived from SECRET_KEY) and override the env values.
"""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from .models import AppSetting
from .config import settings as env

# settings whose values are secrets: encrypted at rest, never returned to the UI
SECRET_KEYS = {
    "anthropic_api_key", "gemini_api_key", "openai_api_key", "meta_access_token",
    "custom_embed_api_key",
}


def _fernet() -> Fernet:
    key = base64.urlsafe_b64encode(hashlib.sha256(env.secret_key.encode()).digest())
    return Fernet(key)


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str | None:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        return None  # e.g. SECRET_KEY changed -> treat as not set


def get_setting(db: Session, key: str, default=None):
    row = db.get(AppSetting, key)
    if row is None:
        return default
    val = row.value.get("v", default) if isinstance(row.value, dict) else row.value
    if key in SECRET_KEYS and isinstance(row.value, dict) and row.value.get("enc"):
        plain = decrypt(val or "")
        return plain if plain else default
    return val


def set_setting(db: Session, key: str, value) -> None:
    if key in SECRET_KEYS and value:
        stored = {"v": encrypt(str(value).strip()), "enc": True}
    else:
        stored = {"v": value}
    row = db.get(AppSetting, key)
    if row is None:
        db.add(AppSetting(key=key, value=stored))
    else:
        row.value = stored
    db.commit()


def clear_setting(db: Session, key: str) -> None:
    """Remove a panel override so the env default (if any) applies again."""
    row = db.get(AppSetting, key)
    if row is not None:
        db.delete(row)
        db.commit()


def key_source(db: Session, key: str) -> str:
    """Where a secret comes from: 'panel', 'env' or 'none' (for the UI)."""
    row = db.get(AppSetting, key)
    if row is not None and get_setting(db, key):
        return "panel"
    if getattr(env, key, ""):
        return "env"
    return "none"


def mask(value: str) -> str:
    if not value:
        return ""
    return ("•" * 8) + value[-4:] if len(value) > 8 else "••••"


def llm_config(db: Session) -> dict:
    return {
        "provider": get_setting(db, "llm_provider", env.llm_provider),
        "model": get_setting(db, "llm_model", env.llm_model),
        "anthropic_api_key": get_setting(db, "anthropic_api_key", env.anthropic_api_key),
        "gemini_api_key": get_setting(db, "gemini_api_key", env.gemini_api_key),
        "openai_api_key": get_setting(db, "openai_api_key", env.openai_api_key),
    }


def embed_config(db: Session) -> dict:
    """Which embedding provider turns document text into vectors (see rag/embed.py)."""
    llm = llm_config(db)
    return {
        "provider": get_setting(db, "embed_provider", "local"),
        "model": get_setting(db, "embed_model", ""),          # "" = provider default
        "dimensions": get_setting(db, "embed_dimensions", None),  # gemini/openai/custom only
        "base_url": get_setting(db, "embed_base_url", ""),     # custom only
        "gemini_api_key": llm["gemini_api_key"],
        "openai_api_key": llm["openai_api_key"],
        "custom_embed_api_key": get_setting(db, "custom_embed_api_key", ""),
    }


def extract_config(db: Session) -> dict:
    """How text is pulled out of uploaded documents (see rag/extract.py).

    provider: local (pypdf/docx/xlsx, free) | gemini | claude | openai (AI reads the file)
    mode:     auto   = AI only for images and PDFs where local extraction finds little text
              always = AI for every PDF and image
    """
    llm = llm_config(db)
    return {
        "provider": get_setting(db, "extract_provider", "local"),
        "model": get_setting(db, "extract_model", ""),  # "" = provider default
        "mode": get_setting(db, "extract_mode", "auto"),
        "anthropic_api_key": llm["anthropic_api_key"],
        "gemini_api_key": llm["gemini_api_key"],
        "openai_api_key": llm["openai_api_key"],
    }


def wa_config(db: Session) -> dict:
    return {
        "provider": get_setting(db, "wa_provider", env.wa_provider),
        "bridge_url": env.wa_bridge_url,
        "bridge_token": env.wa_bridge_token,
        "meta_phone_number_id": get_setting(db, "meta_phone_number_id", env.meta_phone_number_id),
        "meta_waba_id": get_setting(db, "meta_waba_id", ""),
        "meta_access_token": get_setting(db, "meta_access_token", env.meta_access_token),
        "meta_verify_token": env.meta_verify_token,
        "meta_app_secret": env.meta_app_secret,
    }


def tag_defs(db: Session) -> list[dict]:
    """The reply tags as [{name, label, color, description, hot, handover, builtin}].

    Older installs stored a plain list of names; those are upgraded on read.
    Built-in tags are always present.
    """
    from .models import DEFAULT_TAG_DEFS, BUILTIN_TAGS
    defaults = {t["name"]: t for t in DEFAULT_TAG_DEFS}
    stored = get_setting(db, "tags", None) or [t["name"] for t in DEFAULT_TAG_DEFS]
    out, seen = [], set()
    for item in stored:
        d = {"name": item} if isinstance(item, str) else dict(item or {})
        name = d.get("name")
        if not name or name in seen:
            continue
        base = defaults.get(name, {"label": name.replace("_", " ").capitalize(), "color": "slate",
                                   "hot": False, "handover": False, "description": ""})
        merged = {**base, **{k: v for k, v in d.items() if v is not None}, "name": name}
        merged["builtin"] = name in BUILTIN_TAGS
        out.append(merged)
        seen.add(name)
    for t in DEFAULT_TAG_DEFS:  # a built-in tag can't go missing
        if t["name"] not in seen:
            out.append({**t, "builtin": True})
    return out


def tags(db: Session) -> list[str]:
    return [t["name"] for t in tag_defs(db)]
