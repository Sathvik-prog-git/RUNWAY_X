"""RUNWAY X API entrypoint (supports PostgreSQL via DATABASE_URL and SQLite locally).

Run from the backend folder:  uvicorn main:app --reload --port 8000
"""
from __future__ import annotations

import os
import time
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import db_core
from auth_routes import router as auth_router
from config import BACKEND_DIR, Settings, _load_dotenv, load_settings
from db import init_db
from logging_config import RequestContextMiddleware, configure_logging
from register_routes import router as register_router
from routers.ai import router as ai_router
from routers.dashboard import router as dashboard_router
from routers.forecast import router as forecast_router
from routers.manufacturing import router as manufacturing_router
from routers.orders import router as orders_router
from routers.transactions import router as transactions_router
from security import LoginThrottle

API_VERSION = "0.5.0"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _origin_of(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlparse(url)
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else None


def configure_app(app: FastAPI, settings: Settings | None = None) -> FastAPI:
    """Attach config, database, middleware, and all routes to a FastAPI instance."""
    settings = settings or load_settings()
    settings.validate_for_server()
    configure_logging(settings.log_level, json_output=(settings.environment == "production"))
    if settings.is_postgres:
        db_core.init_app_schema(settings)
    else:
        init_db(settings.database_path)

    app.state.settings = settings
    app.state.clock = time.time
    app.state.throttle = LoginThrottle(
        settings.login_max_failures, settings.login_window_minutes * 60, clock=lambda: app.state.clock()
    )
    app.state.register_throttle = LoginThrottle(
        settings.register_max_attempts, 3600, clock=lambda: app.state.clock()
    )
    allowed = set(settings.allowed_origins)

    @app.middleware("http")
    async def origin_guard(request: Request, call_next):
        if request.method in UNSAFE_METHODS:
            origin = request.headers.get("origin") or _origin_of(request.headers.get("referer"))
            if origin not in allowed:
                return JSONResponse({"detail": "Request origin not allowed."}, status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/api/auth"):
            response.headers["Cache-Control"] = "no-store"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    app.add_middleware(RequestContextMiddleware)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )

    app.include_router(auth_router)
    app.include_router(register_router)
    app.include_router(transactions_router)
    app.include_router(forecast_router)
    app.include_router(dashboard_router)
    app.include_router(orders_router)
    app.include_router(manufacturing_router)
    app.include_router(ai_router)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": API_VERSION}

    @app.get("/api/health/ready")
    def readiness():
        db_core.ping(settings)
        return {
            "status": "ok",
            "version": API_VERSION,
            "database": "postgresql" if settings.is_postgres else "sqlite",
        }

    return app


def create_app(settings: Settings | None = None) -> FastAPI:
    return configure_app(FastAPI(title="RUNWAY X API", version=API_VERSION), settings)


# Literal top-level FastAPI instance so Vercel's AST scanner and uvicorn always detect `main:app`.
app = FastAPI(title="RUNWAY X API", version=API_VERSION)

if os.environ.get("VERCEL"):
    os.environ.setdefault("ENVIRONMENT", "production")
    os.environ.setdefault("COOKIE_SECURE", "true")
_load_dotenv(BACKEND_DIR / ".env")
if len(os.environ.get("SECRET_KEY", "")) >= 32:
    configure_app(app, load_settings())
