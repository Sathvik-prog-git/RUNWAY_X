"""Explicit top-level FastAPI ASGI entrypoint for Vercel and production servers.

`backend/main.py` stays lazy (`__getattr__`) so importing `create_app` in pytest needs no SECRET_KEY.
"""
from __future__ import annotations

import os

os.environ.setdefault("ENVIRONMENT", "production")
os.environ.setdefault("COOKIE_SECURE", "true")

from main import create_app  # noqa: E402

app = create_app()
