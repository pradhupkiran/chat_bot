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
SECRET_KEYS = {"anthropic_api_key", "gemini_api_key", "openai_api_key", "meta_access_token"}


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


def wa_config(db: Session) -> dict:
    return {
        "provider": get_setting(db, "wa_provider", env.wa_provider),
        "bridge_url": env.wa_bridge_url,
        "bridge_token": env.wa_bridge_token,
        "meta_phone_number_id": get_setting(db, "meta_phone_number_id", env.meta_phone_number_id),
        "meta_access_token": get_setting(db, "meta_access_token", env.meta_access_token),
        "meta_verify_token": env.meta_verify_token,
        "meta_app_secret": env.meta_app_secret,
    }


def tags(db: Session) -> list[str]:
    from .models import DEFAULT_TAGS
    return get_setting(db, "tags", DEFAULT_TAGS)
