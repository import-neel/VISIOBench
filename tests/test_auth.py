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


def test_workspace_isolation_and_reset(tmp_path, monkeypatch):
    import backend.storage as storage_mod

    guest_charts = tmp_path / "guest_charts"
    guest_ds = tmp_path / "guest_ds"
    guest_qs = tmp_path / "guest_qs"
    guest_res = tmp_path / "guest_res"
    workspaces_root = tmp_path / "data_root"
    for p in (guest_charts, guest_ds, guest_qs, guest_res, workspaces_root):
        p.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(auth_module, "DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(auth_module, "SECRET_PATH", tmp_path / ".auth_secret")
    monkeypatch.setattr(api_module, "CHARTS_DIR", guest_charts)
    monkeypatch.setattr(api_module, "DATASETS_DIR", guest_ds)
    monkeypatch.setattr(api_module, "QUESTIONS_DIR", guest_qs)
    monkeypatch.setattr(api_module, "RESULTS_DIR", guest_res)
    monkeypatch.setattr(api_module, "DATA_DIR", workspaces_root)
    monkeypatch.setattr(storage_mod, "DATA_DIR", workspaces_root)

    client = TestClient(api_module.app)

    # Guest generates a batch first
    guest_gen = client.post(
        "/api/batches/generate",
        json={"num_charts": 1, "chart_types": ["bar"], "complexity": "low", "seed": 7, "questions_per_chart": 2},
    )
    assert guest_gen.status_code == 200
    assert client.get("/api/overview").json()["total_charts"] == 1

    # New Account A starts completely fresh with 0 records (does NOT see Guest's 1 chart)
    user_a = client.post(
        "/api/auth/register",
        json={"name": "User A", "email": "a@test.ai", "password": "password123"},
    ).json()
    headers_a = {"Authorization": f"Bearer {user_a['token']}"}
    ov_a = client.get("/api/overview", headers=headers_a).json()
    assert ov_a["total_charts"] == 0
    assert ov_a["total_questions"] == 0
    assert ov_a["recent_runs"] == []

    # User A generates 2 charts
    gen_a = client.post(
        "/api/batches/generate",
        headers=headers_a,
        json={"num_charts": 2, "chart_types": ["line"], "complexity": "low", "seed": 9, "questions_per_chart": 3},
    )
    assert gen_a.status_code == 200
    assert client.get("/api/overview", headers=headers_a).json()["total_charts"] == 2
    img_a = gen_a.json()["datasets"][0]["image_filename"]
    assert client.get(f"/api/charts/{img_a}?token={user_a['token']}").status_code == 200
    assert client.get(f"/api/charts/{img_a}").status_code == 404

    # New Account B also starts completely fresh with 0 records
    user_b = client.post(
        "/api/auth/register",
        json={"name": "User B", "email": "b@test.ai", "password": "password123"},
    ).json()
    headers_b = {"Authorization": f"Bearer {user_b['token']}"}
    ov_b = client.get("/api/overview", headers=headers_b).json()
    assert ov_b["total_charts"] == 0
    assert client.get(f"/api/charts/{img_a}?token={user_b['token']}").status_code == 404

    # User A resets workspace -> User A returns to 0 while Guest still has 1
    reset_a = client.post("/api/workspace/reset", headers=headers_a)
    assert reset_a.status_code == 200
    assert reset_a.json()["charts_deleted"] == 2
    assert client.get("/api/overview", headers=headers_a).json()["total_charts"] == 0
    assert client.get("/api/overview").json()["total_charts"] == 1
