import time

import pytest

from config import Settings

ORIGIN = "http://localhost:5173"
EMAIL = "owner@example.com"
# Test-only credentials: they exist only inside a temporary database created for each test.
PASSWORD = "correct-horse-battery-staple"


@pytest.fixture
def settings(tmp_path):
    return Settings(
        secret_key="t" * 48,
        database_path=str(tmp_path / "test.db"),
        allowed_origins=(ORIGIN,),
        environment="test",
    )


def register_and_login(client, email=EMAIL, company="Acme Manufacturing", gstin=None):
    """Helper for tests that need an authenticated company OWNER session + CSRF headers."""
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Owner",
            "email": email,
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "company_name": company,
            "phone": "9876543210",
            "gstin": gstin,
        },
    )
    assert resp.status_code == 201, resp.text
    csrf = resp.json()["csrfToken"]
    return {"X-CSRF-Token": csrf}
