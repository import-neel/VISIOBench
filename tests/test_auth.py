"""Tests for SQLite PBKDF2 + HMAC authentication routes and token validation."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend import api as api_module
from backend import auth as auth_module


def test_register_login_me_and_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(auth_module, "DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(auth_module, "SECRET_PATH", tmp_path / ".auth_secret")
    monkeypatch.delenv("VISIOBENCH_AUTH_SECRET", raising=False)

    client = TestClient(api_module.app)

    # 1. Missing bearer token rejected
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401

    # 2. Register new researcher
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": "Ada@VisioBench.ai",
            "password": "securepassword123",
        },
    )
    assert reg.status_code == 200
    reg_body = reg.json()
    assert reg_body["user"]["email"] == "ada@visiobench.ai"
    assert reg_body["user"]["name"] == "Ada Lovelace"
    token = reg_body["token"]

    # 3. Duplicate registration rejected cleanly
    dup = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Two",
            "email": "ada@visiobench.ai",
            "password": "anotherpassword",
        },
    )
    assert dup.status_code == 409

    # 4. Token resolves /api/auth/me
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "ada@visiobench.ai"

    # 5. Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "ada@visiobench.ai", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # 6. Valid login succeeds
    good_login = client.post(
        "/api/auth/login",
        json={"email": "ada@visiobench.ai", "password": "securepassword123"},
    )
    assert good_login.status_code == 200
    assert good_login.json()["user"]["name"] == "Ada Lovelace"

    # 7. Tampered token rejected
    tampered = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}x"})
    assert tampered.status_code == 401
