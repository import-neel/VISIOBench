"""FastAPI server for VISIOBENCH visual reasoning benchmark platform."""

from __future__ import annotations

import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.auth import (
    AuthResponse,
    AuthUser,
    LoginRequest,
    RegisterRequest,
    authenticate_user,
    register_user,
    verify_session_token,
)
from backend.config import (
    CHARTS_DIR,
    DATASETS_DIR,
    DEFAULT_MODEL,
    FRONTEND_DIST_DIR,
    QUESTIONS_DIR,
    RESULTS_DIR,
    SUGGESTED_MODELS,
    SUPPORTED_CHART_TYPES,
    SUPPORTED_COMPLEXITIES,
)
from backend.metrics import compute_metrics
from backend.model_evaluator import (
    MissingApiKeyError,
    create_genai_client,
    evaluate_single_question,
    list_available_vision_models,
    resolve_api_key,
)
from backend.models import (
    BenchmarkRun,
    EvaluationConfig,
    GenerateBenchmarkRequest,
    QuestionEvaluationResult,
)
from backend.pipeline import generate_benchmark_batch
from backend.storage import (
    export_batch_zip,
    export_run_csv,
    export_run_markdown_report,
    list_batches,
    list_runs,
    load_batch,
    load_run,
    save_run,
)

app = FastAPI(
    title="VISIOBENCH API",
    description="Automated Visual Reasoning Benchmark Platform for Multimodal AI Models",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_RUNS_LOCK = threading.Lock()
_ACTIVE_RUNS: dict[str, BenchmarkRun] = {}


def _is_env_api_key_configured() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def _get_run_state(run_id: str) -> BenchmarkRun | None:
    with _RUNS_LOCK:
        active = _ACTIVE_RUNS.get(run_id)
        if active is not None:
            return active
    return load_run(run_id)


def _execute_evaluation_run(
    run_id: str,
    config: EvaluationConfig,
    api_key: str,
    client_override: Any = None,
) -> None:
    """Background worker that evaluates selected questions against Gemini Vision."""
    batch = load_batch(config.batch_id) if config.batch_id else None
    if batch is None:
        with _RUNS_LOCK:
            if run_id in _ACTIVE_RUNS:
                _ACTIVE_RUNS[run_id].status = "failed"
                _ACTIVE_RUNS[run_id].error_summary = f"Batch '{config.batch_id}' not found."
                _ACTIVE_RUNS[run_id].completed_at = datetime.now(timezone.utc).isoformat()
                save_run(_ACTIVE_RUNS[run_id])
        return

    questions = batch.questions
    if config.question_ids:
        id_set = set(config.question_ids)
        questions = [q for q in questions if q.question.question_id in id_set]
    if config.max_questions is not None:
        questions = questions[: config.max_questions]

    datasets_by_id = {d.chart_id: d for d in batch.datasets}
    client = client_override or create_genai_client(api_key)
    results: list[QuestionEvaluationResult] = []

    try:
        for idx, item in enumerate(questions, start=1):
            ds = datasets_by_id[item.question.chart_id]
            res = evaluate_single_question(
                client=client,
                model_name=config.model_name,
                bundle_item=item,
                dataset=ds,
                charts_dir=CHARTS_DIR,
                temperature=config.temperature,
            )
            results.append(res)
            live_metrics = compute_metrics(results)
            with _RUNS_LOCK:
                run_obj = _ACTIVE_RUNS[run_id]
                run_obj.completed_questions = idx
                run_obj.results = list(results)
                run_obj.metrics = live_metrics
            if idx < len(questions) and config.request_delay_ms > 0:
                import time
                time.sleep(config.request_delay_ms / 1000.0)

        final_metrics = compute_metrics(results)
        has_api_errs = final_metrics.api_error_count > 0 or final_metrics.missing_response_count > 0
        final_status = "completed_with_errors" if has_api_errs else "completed"
        with _RUNS_LOCK:
            run_obj = _ACTIVE_RUNS[run_id]
            run_obj.status = final_status
            run_obj.completed_at = datetime.now(timezone.utc).isoformat()
            run_obj.results = results
            run_obj.metrics = final_metrics
            save_run(run_obj)
    except Exception as exc:
        with _RUNS_LOCK:
            run_obj = _ACTIVE_RUNS[run_id]
            run_obj.status = "failed"
            run_obj.completed_at = datetime.now(timezone.utc).isoformat()
            run_obj.error_summary = f"{type(exc).__name__}: {str(exc)}"
            run_obj.results = results
            run_obj.metrics = compute_metrics(results) if results else None
            save_run(run_obj)


@app.post("/api/auth/register", response_model=AuthResponse)
def api_register(req: RegisterRequest) -> AuthResponse:
    try:
        return register_user(req)
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/auth/login", response_model=AuthResponse)
def api_login(req: LoginRequest) -> AuthResponse:
    result = authenticate_user(req)
    if result is None:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    return result


@app.get("/api/auth/me")
def api_me(authorization: str | None = Header(default=None)) -> dict[str, AuthUser]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token.")
    token = authorization.split(" ", 1)[1].strip()
    user = verify_session_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")
    return {"user": user}


@app.post("/api/auth/logout")
def api_logout() -> dict[str, bool]:
    return {"logged_out": True}


@app.get("/api/health")
def get_health() -> dict[str, Any]:
    batches = list_batches()
    runs = list_runs()
    total_charts = sum(b.num_charts for b in batches)
    total_questions = sum(len(b.questions) for b in batches)
    return {
        "status": "ready",
        "api_key_configured": _is_env_api_key_configured(),
        "default_model": DEFAULT_MODEL,
        "suggested_models": SUGGESTED_MODELS,
        "supported_chart_types": list(SUPPORTED_CHART_TYPES),
        "supported_complexities": list(SUPPORTED_COMPLEXITIES),
        "totals": {
            "batches": len(batches),
            "charts": total_charts,
            "questions": total_questions,
            "runs": len(runs),
        },
    }


@app.get("/api/models")
def api_list_models(x_gemini_api_key: str | None = Header(default=None)) -> dict[str, Any]:
    """Return suggested models plus live-discovered Gemini models when an API key is available."""
    try:
        key = resolve_api_key(x_gemini_api_key)
        live = list_available_vision_models(key)
        if live:
            suggested_ids = {m["id"]: m for m in SUGGESTED_MODELS}
            merged: list[dict[str, str]] = []
            seen: set[str] = set()
            for preset in SUGGESTED_MODELS:
                if any(item["id"] == preset["id"] for item in live):
                    merged.append(preset)
                    seen.add(preset["id"])
            for item in live:
                if item["id"] not in seen:
                    merged.append(suggested_ids.get(item["id"], item))
                    seen.add(item["id"])
            return {"source": "live", "default_model": DEFAULT_MODEL, "models": merged}
    except Exception:
        pass
    return {"source": "preset", "default_model": DEFAULT_MODEL, "models": SUGGESTED_MODELS}


@app.get("/api/overview")
def get_overview() -> dict[str, Any]:
    batches = list_batches()
    disk_runs = list_runs()
    with _RUNS_LOCK:
        active_ids = set(_ACTIVE_RUNS.keys())
        active_list = list(_ACTIVE_RUNS.values())
    all_runs = active_list + [r for r in disk_runs if r.run_id not in active_ids]
    all_runs.sort(key=lambda r: r.created_at, reverse=True)

    total_charts = sum(b.num_charts for b in batches)
    total_questions = sum(len(b.questions) for b in batches)
    total_evaluated = sum(r.metrics.evaluated_valid for r in all_runs if r.metrics is not None)
    latest_run = all_runs[0] if all_runs else None

    recent_runs = [
        {
            "run_id": r.run_id,
            "batch_id": r.batch_id,
            "model_name": r.model_name,
            "status": r.status,
            "created_at": r.created_at,
            "total_questions": r.total_questions,
            "completed_questions": r.completed_questions,
            "overall_accuracy": r.metrics.overall_accuracy if r.metrics else None,
            "evaluated_valid": r.metrics.evaluated_valid if r.metrics else 0,
            "api_error_count": r.metrics.api_error_count if r.metrics else 0,
            "avg_latency_ms": r.metrics.avg_latency_ms if r.metrics else None,
        }
        for r in all_runs[:10]
    ]

    sample_chart = None
    if batches and batches[0].datasets:
        sample_chart = batches[0].datasets[0].model_dump()

    return {
        "api_key_configured": _is_env_api_key_configured(),
        "total_batches": len(batches),
        "total_charts": total_charts,
        "total_questions": total_questions,
        "total_evaluated_questions": total_evaluated,
        "latest_run": recent_runs[0] if recent_runs else None,
        "recent_runs": recent_runs,
        "sample_chart": sample_chart,
        "latest_batch_id": batches[0].batch_id if batches else None,
        "latest_run_full": latest_run.model_dump() if latest_run else None,
    }


@app.get("/api/batches")
def api_list_batches() -> list[dict[str, Any]]:
    batches = list_batches()
    return [
        {
            "batch_id": b.batch_id,
            "created_at": b.created_at,
            "seed": b.seed,
            "complexity": b.complexity,
            "num_charts": b.num_charts,
            "num_questions": len(b.questions),
            "chart_types": b.chart_types,
            "preview_charts": [d.image_filename for d in b.datasets[:4]],
        }
        for b in batches
    ]


@app.get("/api/batches/{batch_id}")
def api_get_batch(batch_id: str) -> dict[str, Any]:
    batch = load_batch(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found.")
    return batch.model_dump()


@app.post("/api/batches/generate")
def api_generate_batch(req: GenerateBenchmarkRequest) -> dict[str, Any]:
    batch = generate_benchmark_batch(
        num_charts=req.num_charts,
        chart_types=req.chart_types,
        num_points=req.num_points,
        complexity=req.complexity,
        seed=req.seed,
        questions_per_chart=req.questions_per_chart,
        chart_theme=req.chart_theme,
        persist=True,
    )
    return batch.model_dump()


@app.delete("/api/batches/{batch_id}")
def api_delete_batch(batch_id: str) -> dict[str, Any]:
    batch = load_batch(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found.")
    for ds in batch.datasets:
        img = CHARTS_DIR / ds.image_filename
        if img.exists():
            img.unlink()
    for path in (
        DATASETS_DIR / f"{batch_id}.json",
        DATASETS_DIR / f"{batch_id}_summary.csv",
        QUESTIONS_DIR / f"{batch_id}.json",
    ):
        if path.exists():
            path.unlink()
    return {"deleted": batch_id}


@app.get("/api/batches/{batch_id}/export")
def api_export_batch(batch_id: str) -> Response:
    batch = load_batch(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found.")
    zip_bytes = export_batch_zip(batch, charts_dir=CHARTS_DIR)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{batch_id}_bundle.zip"'},
    )


@app.get("/api/charts/{filename}")
def api_get_chart_image(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    path = CHARTS_DIR / safe_name
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Chart image not found.")
    return FileResponse(path, media_type="image/png")


@app.post("/api/evaluations/run")
def api_start_evaluation(
    config: EvaluationConfig,
    background_tasks: BackgroundTasks,
    x_gemini_api_key: str | None = Header(default=None),
) -> dict[str, Any]:
    batches = list_batches()
    target_batch_id = config.batch_id or (batches[0].batch_id if batches else None)
    if not target_batch_id:
        raise HTTPException(
            status_code=400,
            detail="No generated dataset batch exists yet. Generate a dataset batch first.",
        )
    batch = load_batch(target_batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{target_batch_id}' not found.")

    try:
        resolved_key = resolve_api_key(x_gemini_api_key)
    except MissingApiKeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    effective_config = config.model_copy(update={"batch_id": target_batch_id})
    questions = batch.questions
    if effective_config.question_ids:
        id_set = set(effective_config.question_ids)
        questions = [q for q in questions if q.question.question_id in id_set]
    if effective_config.max_questions is not None:
        questions = questions[: effective_config.max_questions]

    if not questions:
        raise HTTPException(status_code=400, detail="No matching questions selected for evaluation.")

    now = datetime.now(timezone.utc)
    run_id = f"run_{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    run_obj = BenchmarkRun(
        run_id=run_id,
        batch_id=target_batch_id,
        model_name=effective_config.model_name,
        status="running",
        created_at=now.isoformat(),
        config=effective_config.model_dump(),
        total_questions=len(questions),
        completed_questions=0,
        results=[],
        metrics=None,
    )

    with _RUNS_LOCK:
        _ACTIVE_RUNS[run_id] = run_obj

    background_tasks.add_task(_execute_evaluation_run, run_id, effective_config, resolved_key)
    return {
        "run_id": run_id,
        "batch_id": target_batch_id,
        "model_name": effective_config.model_name,
        "status": "running",
        "total_questions": len(questions),
    }


@app.get("/api/evaluations")
def api_list_evaluations() -> list[dict[str, Any]]:
    disk_runs = list_runs()
    with _RUNS_LOCK:
        active_ids = set(_ACTIVE_RUNS.keys())
        active_list = list(_ACTIVE_RUNS.values())
    all_runs = active_list + [r for r in disk_runs if r.run_id not in active_ids]
    all_runs.sort(key=lambda r: r.created_at, reverse=True)
    return [
        {
            "run_id": r.run_id,
            "batch_id": r.batch_id,
            "model_name": r.model_name,
            "status": r.status,
            "created_at": r.created_at,
            "completed_at": r.completed_at,
            "total_questions": r.total_questions,
            "completed_questions": r.completed_questions,
            "overall_accuracy": r.metrics.overall_accuracy if r.metrics else None,
            "evaluated_valid": r.metrics.evaluated_valid if r.metrics else 0,
            "correct_count": r.metrics.correct_count if r.metrics else 0,
            "incorrect_count": r.metrics.incorrect_count if r.metrics else 0,
            "api_error_count": r.metrics.api_error_count if r.metrics else 0,
            "avg_latency_ms": r.metrics.avg_latency_ms if r.metrics else None,
        }
        for r in all_runs
    ]


@app.get("/api/evaluations/{run_id}")
def api_get_evaluation(run_id: str) -> dict[str, Any]:
    run_obj = _get_run_state(run_id)
    if run_obj is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return run_obj.model_dump()


@app.get("/api/evaluations/{run_id}/export/csv")
def api_export_run_csv(run_id: str) -> Response:
    run_obj = _get_run_state(run_id)
    if run_obj is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    csv_text = export_run_csv(run_obj)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{run_id}.csv"'},
    )


@app.get("/api/evaluations/{run_id}/export/json")
def api_export_run_json(run_id: str) -> Response:
    run_obj = _get_run_state(run_id)
    if run_obj is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return Response(
        content=run_obj.model_dump_json(indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{run_id}.json"'},
    )


@app.get("/api/evaluations/{run_id}/export/report")
def api_export_run_report(run_id: str) -> Response:
    run_obj = _get_run_state(run_id)
    if run_obj is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    md = export_run_markdown_report(run_obj)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{run_id}_report.md"'},
    )


# Serve production React build if available
if FRONTEND_DIST_DIR.exists() and (FRONTEND_DIST_DIR / "index.html").exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend_assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        candidate = FRONTEND_DIST_DIR / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST_DIR / "index.html")
