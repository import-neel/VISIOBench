"""End-to-end FastAPI endpoint tests using TestClient."""

from __future__ import annotations

from types import SimpleNamespace
from fastapi.testclient import TestClient

from backend import api as api_module

def test_api_full_lifecycle(tmp_path, monkeypatch):
    charts_dir = tmp_path / "charts"
    datasets_dir = tmp_path / "datasets"
    questions_dir = tmp_path / "questions"
    results_dir = tmp_path / "results"
    for p in (charts_dir, datasets_dir, questions_dir, results_dir):
        p.mkdir(parents=True, exist_ok=True)

    import backend.pipeline as pipeline_mod
    import backend.storage as storage_mod

    monkeypatch.setattr(api_module, "CHARTS_DIR", charts_dir)
    monkeypatch.setattr(api_module, "DATASETS_DIR", datasets_dir)
    monkeypatch.setattr(api_module, "QUESTIONS_DIR", questions_dir)
    monkeypatch.setattr(api_module, "RESULTS_DIR", results_dir)
    monkeypatch.setattr(pipeline_mod, "CHARTS_DIR", charts_dir)
    monkeypatch.setattr(pipeline_mod, "DATASETS_DIR", datasets_dir)
    monkeypatch.setattr(pipeline_mod, "QUESTIONS_DIR", questions_dir)
    monkeypatch.setattr(storage_mod, "CHARTS_DIR", charts_dir)
    monkeypatch.setattr(storage_mod, "DATASETS_DIR", datasets_dir)
    monkeypatch.setattr(storage_mod, "QUESTIONS_DIR", questions_dir)
    monkeypatch.setattr(storage_mod, "RESULTS_DIR", results_dir)

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    client = TestClient(api_module.app)

    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["api_key_configured"] is False

    ov = client.get("/api/overview")
    assert ov.status_code == 200
    assert ov.json()["total_charts"] == 0

    gen = client.post(
        "/api/batches/generate",
        json={
            "num_charts": 2,
            "chart_types": ["bar", "line"],
            "complexity": "low",
            "seed": 42,
            "questions_per_chart": 3,
            "chart_theme": "publication_light",
        },
    )
    assert gen.status_code == 200
    batch = gen.json()
    batch_id = batch["batch_id"]
    assert batch["num_charts"] == 2
    assert len(batch["questions"]) == 6

    img_name = batch["datasets"][0]["image_filename"]
    img_resp = client.get(f"/api/charts/{img_name}")
    assert img_resp.status_code == 200
    assert img_resp.headers["content-type"] == "image/png"

    zip_resp = client.get(f"/api/batches/{batch_id}/export")
    assert zip_resp.status_code == 200
    assert zip_resp.headers["content-type"] == "application/zip"

    no_key = client.post(
        "/api/evaluations/run",
        json={"batch_id": batch_id, "model_name": "gemini-3.5-flash-lite", "max_questions": 2},
    )
    assert no_key.status_code == 400
    assert "GEMINI_API_KEY" in no_key.json()["detail"]

    models_resp = client.get("/api/models")
    assert models_resp.status_code == 200
    assert models_resp.json()["default_model"] == "gemini-3.5-flash-lite"

    class _FakeGenClient:
        class _M:
            @staticmethod
            def generate_content(model, contents, config):
                return SimpleNamespace(text="ANSWER: TestAnswer\nREASONING: Mocked response.")

        models = _M()

    monkeypatch.setattr(api_module, "create_genai_client", lambda key: _FakeGenClient())

    run_resp = client.post(
        "/api/evaluations/run",
        headers={"X-Gemini-Api-Key": "fake_session_key"},
        json={
            "batch_id": batch_id,
            "model_name": "gemini-3.5-flash-lite",
            "max_questions": 2,
            "request_delay_ms": 0,
        },
    )
    assert run_resp.status_code == 200
    run_id = run_resp.json()["run_id"]

    detail = client.get(f"/api/evaluations/{run_id}")
    assert detail.status_code == 200
    djson = detail.json()
    assert djson["status"] == "completed"
    assert djson["completed_questions"] == 2
    assert djson["charts_completed"] == djson["charts_total"]
    assert djson["charts_total"] >= 1
    assert djson["metrics"]["total_questions"] == 2

    assert client.get(f"/api/evaluations/{run_id}/export/csv").status_code == 200
    assert client.get(f"/api/evaluations/{run_id}/export/json").status_code == 200
    assert client.get(f"/api/evaluations/{run_id}/export/report").status_code == 200

    groq_models = client.get("/api/models?provider=groq")
    assert groq_models.status_code == 200
    assert groq_models.json()["provider"] == "groq"

    no_groq_key = client.post(
        "/api/evaluations/run",
        json={
            "batch_id": batch_id,
            "provider": "groq",
            "model_name": "qwen/qwen3.8-27b",
            "max_questions": 1,
        },
    )
    assert no_groq_key.status_code == 400
    assert "GROQ_API_KEY" in no_groq_key.json()["detail"]

    class _FakeGroqClient:
        @staticmethod
        def create_chat_completion(**kwargs):
            return {
                "choices": [{"message": {"content": "ANSWER: TestAnswer\nREASONING: Seen bar."}}]
            }

    monkeypatch.setattr(api_module, "create_groq_client", lambda key: _FakeGroqClient())
    groq_run = client.post(
        "/api/evaluations/run",
        headers={"X-Groq-Api-Key": "gsk_fake_session"},
        json={
            "batch_id": batch_id,
            "provider": "groq",
            "model_name": "qwen/qwen3.8-27b",
            "max_questions": 1,
            "request_delay_ms": 0,
        },
    )
    assert groq_run.status_code == 200
    groq_detail = client.get(f"/api/evaluations/{groq_run.json()['run_id']}").json()
    assert groq_detail["status"] == "completed"
    assert groq_detail["provider"] == "groq"

    del_resp = client.delete(f"/api/batches/{batch_id}")
    assert del_resp.status_code == 200

def test_vercel_sync_evaluation_mode(tmp_path, monkeypatch):
    charts_dir = tmp_path / "charts"
    datasets_dir = tmp_path / "datasets"
    questions_dir = tmp_path / "questions"
    results_dir = tmp_path / "results"
    for p in (charts_dir, datasets_dir, questions_dir, results_dir):
        p.mkdir(parents=True, exist_ok=True)

    import backend.auth as auth_mod
    import backend.pipeline as pipeline_mod
    import backend.storage as storage_mod

    monkeypatch.setattr(api_module, "CHARTS_DIR", charts_dir)
    monkeypatch.setattr(api_module, "DATASETS_DIR", datasets_dir)
    monkeypatch.setattr(api_module, "QUESTIONS_DIR", questions_dir)
    monkeypatch.setattr(api_module, "RESULTS_DIR", results_dir)
    monkeypatch.setattr(pipeline_mod, "CHARTS_DIR", charts_dir)
    monkeypatch.setattr(pipeline_mod, "DATASETS_DIR", datasets_dir)
    monkeypatch.setattr(pipeline_mod, "QUESTIONS_DIR", questions_dir)
    monkeypatch.setattr(storage_mod, "CHARTS_DIR", charts_dir)
    monkeypatch.setattr(storage_mod, "DATASETS_DIR", datasets_dir)
    monkeypatch.setattr(storage_mod, "QUESTIONS_DIR", questions_dir)
    monkeypatch.setattr(storage_mod, "RESULTS_DIR", results_dir)
    monkeypatch.setattr(auth_mod, "DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(auth_mod, "SECRET_PATH", tmp_path / ".auth_secret")
    monkeypatch.setattr(api_module, "IS_VERCEL", True)
    monkeypatch.setattr(auth_mod, "IS_VERCEL", True)

    class _FakeGenClient:
        class _M:
            @staticmethod
            def generate_content(model, contents, config):
                return SimpleNamespace(text="ANSWER: TestAnswer\nREASONING: Vercel sync check.")

        models = _M()

    monkeypatch.setattr(api_module, "create_genai_client", lambda key: _FakeGenClient())

    client = TestClient(api_module.app)
    gen = client.post(
        "/api/batches/generate",
        json={
            "num_charts": 1,
            "chart_types": ["bar"],
            "complexity": "low",
            "seed": 7,
            "questions_per_chart": 2,
            "chart_theme": "publication_light",
        },
    )
    assert gen.status_code == 200
    batch_id = gen.json()["batch_id"]

    run_resp = client.post(
        "/api/evaluations/run",
        headers={"X-Gemini-Api-Key": "fake_vercel_key"},
        json={
            "batch_id": batch_id,
            "model_name": "gemini-3.5-flash-lite",
            "max_questions": 2,
            "request_delay_ms": 0,
        },
    )
    assert run_resp.status_code == 200
    payload = run_resp.json()
    assert payload["status"] == "completed"
    assert payload["run"] is not None
    assert payload["run"]["status"] == "completed"
    assert payload["run"]["completed_questions"] == 2

    reg = client.post(
        "/api/auth/register",
        json={"name": "Vercel Tester", "email": "vercel@example.com", "password": "secretpassword"},
    )
    assert reg.status_code == 200
    token = reg.json()["token"]
    monkeypatch.setattr(auth_mod, "DB_PATH", tmp_path / "cold_start_empty_users.db")
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "vercel@example.com"
