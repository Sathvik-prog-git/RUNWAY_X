import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
os.environ["RUNWAY_DB_PATH"] = ":memory:"

from fastapi.testclient import TestClient  # noqa: E402
import db  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture()
def client():
    db.reset_conn()
    get = db.get_conn()
    get.execute("DELETE FROM transactions")
    get.commit()
    with TestClient(app) as c:
        yield c
    db.reset_conn()
