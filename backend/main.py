"""RUNWAY X API entrypoint.

Run from the backend folder:  uvicorn main:app --reload --port 8000

Provides:
* Authentication & company registration (/api/auth/*)
* Multi-tenant transactions CRUD, pagination & CSV import (/api/transactions*)
* Opening balance (/api/opening-balance)
* Cash-flow forecast, risk analysis, what-if simulation, recommendations, predictions
* Live dashboard aggregation (/api/dashboard*)
* Health & readiness checks (/api/health, /api/health/ready)
"""
from __future__ import annotations

import time
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from auth_routes import router as auth_router
from config import Settings, load_settings
from db import connection, init_db
from logging_config import RequestContextMiddleware, configure_logging
from register_routes import router as register_router
from routers.ai import router as ai_router
from routers.dashboard import router as dashboard_router
from routers.forecast import router as forecast_router
from routers.manufacturing import router as manufacturing_router
from routers.orders import router as orders_router
from routers.transactions import router as transactions_router
from security import LoginThrottle

API_VERSION = "0.4.0"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _origin_of(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlparse(url)
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else None


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    settings.validate_for_server()
    configure_logging(settings.log_level, json_output=(settings.environment == "production"))
    if not settings.is_postgres:
        init_db(settings.database_path)

    app = FastAPI(title="RUNWAY X API", version=API_VERSION)
    app.state.settings = settings
    app.state.clock = time.time  # replaced in tests to simulate time passing
    app.state.throttle = LoginThrottle(
        settings.login_max_failures, settings.login_window_minutes * 60, clock=lambda: app.state.clock()
    )
    app.state.register_throttle = LoginThrottle(
        settings.register_max_attempts, 3600, clock=lambda: app.state.clock()
    )
    allowed = set(settings.allowed_origins)

    @app.middleware("http")
    async def origin_guard(request: Request, call_next):
        """CSRF defence: state-changing requests must come from an allowed origin."""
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

    # Added last so CORS is the outermost layer (handles preflight before origin_guard).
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
        with connection(settings.database_path) as conn:
            conn.execute("SELECT 1").fetchone()
        return {
            "status": "ok",
            "version": API_VERSION,
            "database": "postgresql" if settings.is_postgres else "sqlite",
        }

    return app


_app: FastAPI | None = None


def __getattr__(name: str):
    """Build the app lazily on `uvicorn main:app` so importing this module in tests needs no SECRET_KEY."""
    global _app
    if name == "app":
        if _app is None:
            _app = create_app()
        return _app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
