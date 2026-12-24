"""Vercel Serverless Function entrypoint for the RUNWAY X FastAPI backend."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"

for p in (str(ROOT), str(BACKEND)):
    if p not in sys.path:
        sys.path.insert(0, p)

# Ensure production defaults if omitted on Vercel.
os.environ.setdefault("ENVIRONMENT", "production")
os.environ.setdefault("COOKIE_SECURE", "true")

from main import create_app  # noqa: E402

app = create_app()
