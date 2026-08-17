from __future__ import annotations

import pytest


@pytest.mark.parametrize(
    ("email", "password", "role"),
    [
        ("sme@thoth.com", "sme123", "sme"),
        ("admin@thoth.com", "admin123", "admin"),
        ("user@thoth.com", "user123", "user"),
    ],
)
def test_login_success(client, email, password, role):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    data = res.json()
    assert data["role"] == role
    assert data["email"] == email
    assert data["token"] == "demo-token"


def test_login_invalid_password(client):
    res = client.post("/api/v1/auth/login", json={"email": "sme@thoth.com", "password": "wrong"})
    assert res.status_code == 401
    assert res.json()["detail"]["code"] == "UNAUTHORIZED"


def test_unknown_email_returns_401(client):
    res = client.post("/api/v1/auth/login", json={"email": "nobody@thoth.com", "password": "any"})
    assert res.status_code == 401
