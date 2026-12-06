from fastapi import APIRouter
from . import (
    auth, users, contacts, groups, kb, campaigns, inbox, leads, dashboard,
    settings as settings_api, webhooks,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(contacts.router)
api_router.include_router(groups.router)
api_router.include_router(kb.router)
api_router.include_router(campaigns.router)
api_router.include_router(inbox.router)
api_router.include_router(leads.router)
api_router.include_router(dashboard.router)
api_router.include_router(settings_api.router)
api_router.include_router(webhooks.router)
