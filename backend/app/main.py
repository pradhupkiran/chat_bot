import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import init_db, SessionLocal
from .models import User, ROLE_ADMIN
from .security import hash_password
from .api import api_router

log = logging.getLogger("uvicorn")


def bootstrap_admin():
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            admin = User(
                email=settings.admin_email.lower(),
                name="Admin",
                role=ROLE_ADMIN,
                password_hash=hash_password(settings.admin_password),
            )
            db.add(admin)
            db.commit()
            log.info("Created first admin user: %s", settings.admin_email)
    finally:
        db.close()


def warn_insecure_settings():
    """Log loudly if go-live secrets are still the example defaults."""
    defaults = {
        "SECRET_KEY": (settings.secret_key, {"dev-insecure-change-me", "change_me_to_a_long_random_string"}),
        "ADMIN_PASSWORD": (settings.admin_password, {"admin12345"}),
        "WA_BRIDGE_TOKEN": (settings.wa_bridge_token, {"change_me_bridge_token", ""}),
        "META_VERIFY_TOKEN": (settings.meta_verify_token, {"change_me_verify_token", ""}),
    }
    for name, (value, bad) in defaults.items():
        if value in bad:
            log.warning("SECURITY: %s is still the default value - change it in .env before going live", name)
    if settings.wa_provider == "cloud" and not settings.meta_app_secret:
        log.warning("SECURITY: META_APP_SECRET is empty - Meta webhook signatures are NOT verified")
    if "*" in settings.cors_origins:
        log.warning("SECURITY: CORS_ORIGINS allows every site")


@asynccontextmanager
async def lifespan(app: FastAPI):
    warn_insecure_settings()
    init_db()
    bootstrap_admin()
    yield


app = FastAPI(title="WhatsApp Sales AI Agent", version="1.0.0", lifespan=lifespan)

# The panel calls /api on its own origin (nginx in Docker, the Vite proxy in dev),
# so CORS is only switched on for extra origins listed in CORS_ORIGINS.
_cors = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
if _cors:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(api_router)


@app.get("/health")
@app.get("/api/health")
def health():
    return {"status": "ok"}
