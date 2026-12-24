"""Shared FastAPI dependencies for authentication, CSRF verification, RBAC, and tenant isolation."""
from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException, Request

from auth_routes import current_session
from config import Settings
from security import csrf_token_for, tokens_match


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def require_authenticated_session(request: Request) -> tuple[str, dict]:
    """Return (raw_session_token, session_info) or raise 401."""
    found = current_session(request)
    if found is None:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return found


def require_user(found: tuple[str, dict] = Depends(require_authenticated_session)) -> dict:
    """Require any authenticated user."""
    return found[1]


def require_csrf_user(
    request: Request,
    found: tuple[str, dict] = Depends(require_authenticated_session),
) -> dict:
    """Require an authenticated user AND a valid per-session X-CSRF-Token header (for mutations)."""
    settings: Settings = request.app.state.settings
    raw, info = found
    supplied = request.headers.get("x-csrf-token", "")
    if not supplied or not tokens_match(supplied, csrf_token_for(raw, settings.secret_key)):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token.")
    return info


def require_roles(*allowed_roles: str) -> Callable:
    """RBAC dependency factory: raises 403 if the authenticated user's role is not allowed."""
    allowed = set(allowed_roles)

    def _checker(user: dict = Depends(require_user)) -> dict:
        if user.get("role") not in allowed:
            raise HTTPException(status_code=403, detail="You do not have permission to perform this action.")
        return user

    return _checker


def require_company_id(user: dict) -> int:
    """Extract the authenticated user's company workspace ID, or reject if none is assigned."""
    company_id = user.get("company_id")
    if company_id is None:
        raise HTTPException(status_code=403, detail="No company workspace is associated with this account.")
    return int(company_id)


def require_tenant_read(user: dict = Depends(require_user)) -> tuple[dict, int]:
    """Read dependency returning (user, company_id)."""
    return user, require_company_id(user)


def require_tenant_write(user: dict = Depends(require_csrf_user)) -> tuple[dict, int]:
    """Mutation dependency enforcing session auth + CSRF + company workspace scoping."""
    if user.get("role") not in ("SUPER_ADMIN", "OWNER", "MANAGER", "ACCOUNTANT"):
        raise HTTPException(status_code=403, detail="You do not have permission to modify financial data.")
    return user, require_company_id(user)
