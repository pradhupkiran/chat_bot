from fastapi import APIRouter, Depends
from ..security import require_admin
from . import (
    auth, users, contacts, groups, kb, campaigns, inbox, leads, dashboard,
    settings as settings_api, webhooks, tags, notifications, templates,
)

# Pages only admins see in the panel. Locked here too, so a salesperson's login
# token cannot read the customer list or start a campaign through the API.
ADMIN_ONLY = [Depends(require_admin)]

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(contacts.router, dependencies=ADMIN_ONLY)
api_router.include_router(groups.router, dependencies=ADMIN_ONLY)
api_router.include_router(kb.router, dependencies=ADMIN_ONLY)
api_router.include_router(campaigns.router, dependencies=ADMIN_ONLY)
api_router.include_router(templates.router, dependencies=ADMIN_ONLY)
api_router.include_router(inbox.router)
api_router.include_router(leads.router)
api_router.include_router(dashboard.router)
api_router.include_router(settings_api.router, dependencies=ADMIN_ONLY)
api_router.include_router(tags.router)
api_router.include_router(notifications.router)
api_router.include_router(webhooks.router)
