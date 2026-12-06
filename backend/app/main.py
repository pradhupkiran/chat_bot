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


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    bootstrap_admin()
    yield


app = FastAPI(title="WhatsApp Sales AI Agent", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # the panel is served same-origin via nginx in production
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health")
@app.get("/api/health")
def health():
    return {"status": "ok"}
