"""Salespeople must not reach admin-only APIs (contacts, groups, KB, campaigns, settings)."""
from fastapi.routing import APIRoute

from app.main import app
from app.security import require_admin

ADMIN_PREFIXES = ("/api/contacts", "/api/groups", "/api/kb", "/api/campaigns", "/api/templates", "/api/settings")


def _deps(route: APIRoute):
    out, stack = set(), list(route.dependant.dependencies)
    while stack:
        d = stack.pop()
        out.add(d.call)
        stack.extend(d.dependencies)
    return out


def test_admin_only_routes_require_admin():
    routes = [r for r in app.routes if isinstance(r, APIRoute) and r.path.startswith(ADMIN_PREFIXES)]
    assert len(routes) > 20
    missing = [r.path for r in routes if require_admin not in _deps(r)]
    assert missing == []


ASSIGN = "/api/inbox/conversations/{conv_id}/assign"


def test_only_admin_can_assign_conversations():
    route = next(r for r in app.routes if isinstance(r, APIRoute) and r.path == ASSIGN)
    assert require_admin in _deps(route)


def test_sales_routes_stay_open_to_salespeople():
    for prefix in ("/api/inbox", "/api/leads", "/api/dashboard"):
        routes = [r for r in app.routes if isinstance(r, APIRoute) and r.path.startswith(prefix) and r.path != ASSIGN]
        assert routes
        assert all(require_admin not in _deps(r) for r in routes), prefix
