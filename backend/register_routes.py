"""HTTP endpoint: POST /api/auth/register — create a company and its OWNER account, then sign in.

Works natively on both PostgreSQL (production) and SQLite (local/tests) via db_core.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response

import db_core
from auth_routes import _raw_cookie, _set_session_cookie
from config import Settings
from schemas import RegisterRequest
from security import csrf_token_for, hash_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

GENERIC_DUPLICATE_ERROR = (
    "We couldn't create an account with these details. If you already registered, try signing in instead."
)
GSTIN_TAKEN_ERROR = "This GSTIN is already registered. Check the number, or leave it blank."


@router.post("/register", status_code=201)
def register(body: RegisterRequest, request: Request, response: Response):
    settings: Settings = request.app.state.settings
    throttle = request.app.state.register_throttle
    now = request.app.state.clock()
    client_ip = request.client.host if request.client else "unknown"

    wait = throttle.retry_after(client_ip)
    if wait:
        raise HTTPException(
            status_code=429,
            detail="Too many registration attempts. Please wait a while and try again.",
            headers={"Retry-After": str(wait)},
        )
    throttle.record_failure(client_ip)

    password_hash = hash_password(body.password)
    try:
        with db_core.db_session(settings) as conn:
            user_id, _company_id = db_core.register_owner_record(
                conn,
                full_name=body.full_name,
                email=body.email,
                password_hash=password_hash,
                company_name=body.company_name,
                phone=body.phone,
                gstin=body.gstin,
                now=now,
            )
            old = _raw_cookie(request, settings)
            if old:
                db_core.revoke_session_record(conn, old, now)
            db_core.purge_sessions_records(conn, now)
            raw = db_core.create_session_record(conn, settings, user_id, False, now)
    except db_core.DuplicateEmailError:
        raise HTTPException(status_code=409, detail=GENERIC_DUPLICATE_ERROR) from None
    except db_core.DuplicateGstinError:
        raise HTTPException(status_code=409, detail=GSTIN_TAKEN_ERROR) from None

    _set_session_cookie(response, settings, raw, False)
    return {
        "user": {"id": user_id, "email": body.email, "role": "OWNER"},
        "csrfToken": csrf_token_for(raw, settings.secret_key),
    }
