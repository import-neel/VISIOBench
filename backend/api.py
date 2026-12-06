"""FastAPI server for VISIOBENCH visual reasoning benchmark platform."""

from __future__ import annotations

import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Query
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
    DATA_DIR,
    DATASETS_DIR,
    DEFAULT_GROQ_MODEL,
    DEFAULT_MODEL,
    FRONTEND_DIST_DIR,
    IS_VERCEL,
    QUESTIONS_DIR,
    RESULTS_DIR,
    SUGGESTED_GROQ_MODELS,
    SUGGESTED_MODELS,
    SUPPORTED_CHART_TYPES,
    SUPPORTED_COMPLEXITIES,
)
from backend.metrics import compute_metrics
from backend.model_evaluator import (
    MissingApiKeyError,
    ProviderName,
    create_genai_client,
    create_groq_client,
    evaluate_chart_group,
    group_questions_by_chart,
    infer_provider,
    list_available_groq_models,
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
    WorkspacePaths,
    export_batch_zip,
    export_run_csv,
    export_run_markdown_report,
    get_workspace_paths,
    list_batches,
    list_runs,
    load_batch,
    load_run,
    reset_workspace_files,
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
_ACTIVE_RUNS: dict[str, tuple[str, BenchmarkRun]] = {}

def _is_env_api_key_configured() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())

def _is_groq_env_key_configured() -> bool:
    return bool(os.getenv("GROQ_API_KEY", "").strip())

def _resolve_workspace(
    authorization: str | None = None,
    token_query: str | None = None,
) -> WorkspacePaths:
    raw_token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
    elif token_query:
        raw_token = token_query.strip()

    user = verify_session_token(raw_token) if raw_token else None
    if user is None:
        return WorkspacePaths(
            workspace_id="guest",
            charts_dir=CHARTS_DIR,
            datasets_dir=DATASETS_DIR,
            questions_dir=QUESTIONS_DIR,
            results_dir=RESULTS_DIR,
        )
    ws = get_workspace_paths(user_id=user.id, data_dir=DATA_DIR)
    return ws

def _get_run_state(run_id: str, ws: WorkspacePaths) -> BenchmarkRun | None:
    with _RUNS_LOCK:
        entry = _ACTIVE_RUNS.get(run_id)
        if entry is not None and entry[0] == ws.workspace_id:
            return entry[1]
    return load_run(run_id, results_dir=ws.results_dir)

def _list_workspace_runs(ws: WorkspacePaths) -> list[BenchmarkRun]:
    disk_runs = list_runs(results_dir=ws.results_dir)
    with _RUNS_LOCK:
        active_pairs = [
            (rid, r) for rid, (wid, r) in _ACTIVE_RUNS.items() if wid == ws.workspace_id
        ]
    active_ids = {rid for rid, _ in active_pairs}
    active_list = [r for _, r in active_pairs]
    all_runs = active_list + [r for r in disk_runs if r.run_id not in active_ids]
    all_runs.sort(key=lambda r: r.created_at, reverse=True)
    return all_runs

def _execute_evaluation_run(
    run_id: str,
    ws: WorkspacePaths,
    config: EvaluationConfig,
    provider: ProviderName,
    api_key: str,
    client_override: Any = None,
) -> None:
    """Background worker that evaluates selected questions against Gemini or Groq Vision."""
    batch = (
        load_batch(config.batch_id, datasets_dir=ws.datasets_dir, questions_dir=ws.questions_dir)
        if config.batch_id
        else None
    )
    if batch is None:
        with _RUNS_LOCK:
            if run_id in _ACTIVE_RUNS:
                _, run_obj = _ACTIVE_RUNS[run_id]
                run_obj.status = "failed"
                run_obj.error_summary = f"Batch '{config.batch_id}' not found."
                run_obj.completed_at = datetime.now(timezone.utc).isoformat()
                save_run(run_obj, results_dir=ws.results_dir)
        return

    questions = batch.questions
    if config.question_ids:
        id_set = set(config.question_ids)
        questions = [q for q in questions if q.question.question_id in id_set]
    if config.max_questions is not None:
        questions = questions[: config.max_questions]

    datasets_by_id = {d.chart_id: d for d in batch.datasets}
    if client_override is not None:
        client = client_override
    elif provider == "groq":
        client = create_groq_client(api_key)
    else:
        client = create_genai_client(api_key)

    groups = group_questions_by_chart(questions, datasets_by_id)
    order_map = {q.question.question_id: idx for idx, q in enumerate(questions)}
    results: list[QuestionEvaluationResult] = []
    fatal_reason: str | None = None

    with _RUNS_LOCK:
        if run_id in _ACTIVE_RUNS:
            _, run_obj = _ACTIVE_RUNS[run_id]
            run_obj.charts_total = len(groups)
            run_obj.charts_completed = 0

    def _check_fatal_error(group_res: list[QuestionEvaluationResult]) -> str | None:
        for res in group_res:
            err_upper = (res.error_message or "").upper()
            if res.status == "api_error" and any(
                k in err_upper
                for k in (
                    "NO CREDITS REMAINING",
                    "INSUFFICIENT_QUOTA",
                    "INVALID_API_KEY",
                    "INVALID API KEY",
                    "GROQ HTTP 401",
                    "TOKENS PER DAY",
                    "(TPD)",
                    "REQUESTS PER DAY",
                    "(RPD)",
                )
            ):
                return res.error_message
        return None

    try:
        if provider == "gemini" and len(groups) > 1 and config.request_delay_ms == 0:
            workers = min(3, len(groups))
            completed_charts = 0
            completed_q_count = 0
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = [
                    executor.submit(
                        evaluate_chart_group,
                        client=client,
                        model_name=config.model_name,
                        group_items=g_items,
                        dataset=ds,
                        charts_dir=ws.charts_dir,
                        temperature=config.temperature,
                        provider=provider,
                    )
                    for ds, g_items in groups
                ]
                for fut in as_completed(futures):
                    group_res = fut.result()
                    results.extend(group_res)
                    completed_charts += 1
                    completed_q_count += len(group_res)
                    fatal_hit = _check_fatal_error(group_res)
                    if fatal_hit and not fatal_reason:
                        fatal_reason = fatal_hit
                    with _RUNS_LOCK:
                        _, run_obj = _ACTIVE_RUNS[run_id]
                        run_obj.charts_completed = completed_charts
                        run_obj.completed_questions = min(len(questions), completed_q_count)
        else:
            completed_q_count = 0
            for g_idx, (ds, g_items) in enumerate(groups, start=1):
                group_res = evaluate_chart_group(
                    client=client,
                    model_name=config.model_name,
                    group_items=g_items,
                    dataset=ds,
                    charts_dir=ws.charts_dir,
                    temperature=config.temperature,
                    provider=provider,
                )
                results.extend(group_res)
                completed_q_count += len(group_res)

                fatal_hit = _check_fatal_error(group_res)
                if fatal_hit:
                    fatal_reason = fatal_hit
                    seen_ids = {r.question_id for r in results}
                    for rem_item in questions:
                        rq = rem_item.question
                        if rq.question_id in seen_ids:
                            continue
                        rgt = rem_item.ground_truth
                        rds = datasets_by_id[rq.chart_id]
                        results.append(
                            QuestionEvaluationResult(
                                question_id=rq.question_id,
                                chart_id=rq.chart_id,
                                chart_type=rq.chart_type,
                                complexity=rq.complexity,
                                category=rq.category,
                                question_text=rq.question_text,
                                answer_type=rq.answer_type,
                                expected_answer=rgt.canonical_display,
                                unit=rgt.unit,
                                status="unevaluated",
                                is_correct=None,
                                error_message="Skipped after fatal provider billing/auth error.",
                                computation_trace=rgt.computation_trace,
                                image_filename=rds.image_filename,
                            )
                        )
                    break

                with _RUNS_LOCK:
                    _, run_obj = _ACTIVE_RUNS[run_id]
                    run_obj.charts_completed = g_idx
                    run_obj.completed_questions = min(len(questions), completed_q_count)

                if g_idx < len(groups) and config.request_delay_ms > 0:
                    time.sleep(config.request_delay_ms / 1000.0)

        results.sort(key=lambda r: order_map.get(r.question_id, 10**9))
        final_metrics = compute_metrics(results)
        has_api_errs = (
            final_metrics.api_error_count > 0
            or final_metrics.missing_response_count > 0
            or final_metrics.unevaluated_count > 0
        )
        final_status = "completed_with_errors" if has_api_errs else "completed"
        with _RUNS_LOCK:
            _, run_obj = _ACTIVE_RUNS[run_id]
            run_obj.status = final_status
            run_obj.completed_at = datetime.now(timezone.utc).isoformat()
            run_obj.charts_completed = len(groups)
            run_obj.completed_questions = len(questions)
            run_obj.results = results
            run_obj.metrics = final_metrics
            if fatal_reason:
                run_obj.error_summary = fatal_reason
            save_run(run_obj, results_dir=ws.results_dir)
    except Exception as exc:
        with _RUNS_LOCK:
            _, run_obj = _ACTIVE_RUNS[run_id]
            run_obj.status = "failed"
            run_obj.completed_at = datetime.now(timezone.utc).isoformat()
            run_obj.error_summary = f"{type(exc).__name__}: {str(exc)}"
            run_obj.results = results
            run_obj.metrics = compute_metrics(results) if results else None
            save_run(run_obj, results_dir=ws.results_dir)

@app.post("/api/auth/register", response_model=AuthResponse)
def api_register(req: RegisterRequest) -> AuthResponse:
    try:
        resp = register_user(req)
        get_workspace_paths(user_id=resp.user.id, data_dir=DATA_DIR)
        return resp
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

@app.post("/api/workspace/reset")
def api_reset_workspace(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Reset all generated charts, datasets, questions, and evaluation runs in the active workspace."""
    ws = _resolve_workspace(authorization)
    with _RUNS_LOCK:
        to_remove = [rid for rid, (wid, _) in _ACTIVE_RUNS.items() if wid == ws.workspace_id]
        for rid in to_remove:
            del _ACTIVE_RUNS[rid]
    counts = reset_workspace_files(ws)
    return {"reset": True, "workspace_id": ws.workspace_id, **counts}

@app.get("/api/health")
def get_health(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    ws = _resolve_workspace(authorization)
    batches = list_batches(datasets_dir=ws.datasets_dir, questions_dir=ws.questions_dir)
    runs = _list_workspace_runs(ws)
    total_charts = sum(b.num_charts for b in batches)
    total_questions = sum(len(b.questions) for b in batches)
    return {
        "status": "ready",
        "workspace_id": ws.workspace_id,
        "api_key_configured": _is_env_api_key_configured(),
        "gemini_api_key_configured": _is_env_api_key_configured(),
        "groq_api_key_configured": _is_groq_env_key_configured(),
        "default_model": DEFAULT_MODEL,
        "default_groq_model": DEFAULT_GROQ_MODEL,
        "suggested_models": SUGGESTED_MODELS,
        "suggested_groq_models": SUGGESTED_GROQ_MODELS,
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
def api_list_models(
    provider: str = Query(default="gemini"),
    x_gemini_api_key: str | None = Header(default=None),
    x_groq_api_key: str | None = Header(default=None),
) -> dict[str, Any]:
    """Return suggested models plus live-discovered models for Gemini or Groq Vision."""
    norm_provider: ProviderName = "groq" if provider.strip().lower() == "groq" else "gemini"
    presets = SUGGESTED_GROQ_MODELS if norm_provider == "groq" else SUGGESTED_MODELS
    default_id = DEFAULT_GROQ_MODEL if norm_provider == "groq" else DEFAULT_MODEL
    header_key = x_groq_api_key if norm_provider == "groq" else x_gemini_api_key
    try:
        key = resolve_api_key(header_key, provider=norm_provider)
        live = (
            list_available_groq_models(key)
            if norm_provider == "groq"
            else list_available_vision_models(key)
        )
        if live:
            suggested_ids = {m["id"]: m for m in presets}
            merged: list[dict[str, str]] = []
            seen: set[str] = set()
            for preset in presets:
                if any(item["id"] == preset["id"] for item in live):
                    merged.append(preset)
                    seen.add(preset["id"])
            for item in live:
                if item["id"] not in seen:
                    merged.append(suggested_ids.get(item["id"], item))
                    seen.add(item["id"])
            return {"source": "live", "provider": norm_provider, "default_model": default_id, "models": merged}
    except Exception:
        pass
    return {"source": "preset", "provider": norm_provider, "default_model": default_id, "models": presets}

@app.get("/api/overview")
def get_overview(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    ws = _resolve_workspace(authorization)
    batches = list_batches(datasets_dir=ws.datasets_dir, questions_dir=ws.questions_dir)
    all_runs = _list_workspace_runs(ws)

    total_charts = sum(b.num_charts for b in batches)
    total_questions = sum(len(b.questions) for b in batches)
    total_evaluated = sum(r.metrics.evaluated_valid for r in all_runs if r.metrics is not None)
    latest_run = all_runs[0] if all_runs else None

    recent_runs = [
        {
            "run_id": r.run_id,
            "batch_id": r.batch_id,
            "provider": getattr(r, "provider", infer_provider(r.model_name)),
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
        "workspace_id": ws.workspace_id,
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
def api_list_batches(authorization: str | None = Header(default=None)) -> list[dict[str, Any]]:
    ws = _resolve_workspace(authorization)
    batches = list_batches(datasets_dir=ws.datasets_dir, questions_dir=ws.questions_dir)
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
def api_get_batch(batch_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    ws = _resolve_workspace(authorization)
    batch = load_batch(batch_id, datasets_dir=ws.datasets_dir, questions_dir=ws.questions_dir)
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found.")
    return batch.model_dump()

@app.post("/api/batches/generate")
def api_generate_batch(
    req: GenerateBenchmarkRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    ws = _resolve_workspace(authorization)
    batch = generate_benchmark_batch(
        num_charts=req.num_charts,
        chart_types=req.chart_types,
        num_points=req.num_points,
        complexity=req.complexity,
        seed=req.seed,
        questions_per_chart=req.questions_per_chart,
        chart_theme=req.chart_theme,
        charts_dir=ws.charts_dir,
        datasets_dir=ws.datasets_dir,
        questions_dir=ws.questions_dir,
        persist=True,
    )
    return batch.model_dump()

@app.delete("/api/batches/{batch_id}")
def api_delete_batch(batch_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    ws = _resolve_workspace(authorization)
    batch = load_batch(batch_id, datasets_dir=ws.datasets_dir, questions_dir=ws.questions_dir)
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found.")
    for ds in batch.datasets:
        img = ws.charts_dir / ds.image_filename
        if img.exists():
            img.unlink()
    for path in (
        ws.datasets_dir / f"{batch_id}.json",
        ws.datasets_dir / f"{batch_id}_summary.csv",
        ws.questions_dir / f"{batch_id}.json",
    ):
        if path.exists():
            path.unlink()
    return {"deleted": batch_id}

@app.get("/api/batches/{batch_id}/export")
def api_export_batch(
    batch_id: str,
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> Response:
    ws = _resolve_workspace(authorization, token_query=token)
    batch = load_batch(batch_id, datasets_dir=ws.datasets_dir, questions_dir=ws.questions_dir)
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found.")
    zip_bytes = export_batch_zip(batch, charts_dir=ws.charts_dir)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{batch_id}_bundle.zip"'},
    )

@app.get("/api/charts/{filename}")
def api_get_chart_image(
    filename: str,
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> FileResponse:
    ws = _resolve_workspace(authorization, token_query=token)
    safe_name = Path(filename).name
    path = ws.charts_dir / safe_name
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Chart image not found.")
    return FileResponse(path, media_type="image/png")

@app.post("/api/evaluations/run")
def api_start_evaluation(
    config: EvaluationConfig,
    background_tasks: BackgroundTasks,
    x_gemini_api_key: str | None = Header(default=None),
    x_groq_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    ws = _resolve_workspace(authorization)
    batches = list_batches(datasets_dir=ws.datasets_dir, questions_dir=ws.questions_dir)
    target_batch_id = config.batch_id or (batches[0].batch_id if batches else None)
    if not target_batch_id:
        raise HTTPException(
            status_code=400,
            detail="No generated dataset batch exists yet. Generate a dataset batch first.",
        )
    batch = load_batch(target_batch_id, datasets_dir=ws.datasets_dir, questions_dir=ws.questions_dir)
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{target_batch_id}' not found.")

    active_provider = infer_provider(config.model_name, config.provider)
    explicit_key = x_groq_api_key if active_provider == "groq" else x_gemini_api_key
    try:
        resolved_key = resolve_api_key(explicit_key, provider=active_provider)
    except MissingApiKeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    effective_config = config.model_copy(
        update={"batch_id": target_batch_id, "provider": active_provider}
    )
    questions = batch.questions
    if effective_config.question_ids:
        id_set = set(effective_config.question_ids)
        questions = [q for q in questions if q.question.question_id in id_set]
    if effective_config.max_questions is not None:
        questions = questions[: effective_config.max_questions]

    if not questions:
        raise HTTPException(status_code=400, detail="No matching questions selected for evaluation.")

    charts_count = len({q.question.chart_id for q in questions})
    now = datetime.now(timezone.utc)
    run_id = f"run_{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    run_obj = BenchmarkRun(
        run_id=run_id,
        batch_id=target_batch_id,
        provider=active_provider,
        model_name=effective_config.model_name,
        status="running",
        created_at=now.isoformat(),
        config=effective_config.model_dump(),
        total_questions=len(questions),
        completed_questions=0,
        charts_total=charts_count,
        charts_completed=0,
        results=[],
        metrics=None,
    )

    with _RUNS_LOCK:
        _ACTIVE_RUNS[run_id] = (ws.workspace_id, run_obj)

    if IS_VERCEL or bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV")):
        _execute_evaluation_run(run_id, ws, effective_config, active_provider, resolved_key)
        completed_run = _get_run_state(run_id, ws)
        return {
            "run_id": run_id,
            "batch_id": target_batch_id,
            "provider": active_provider,
            "model_name": effective_config.model_name,
            "status": completed_run.status if completed_run else "completed",
            "total_questions": len(questions),
            "run": completed_run.model_dump() if completed_run else None,
        }

    background_tasks.add_task(
        _execute_evaluation_run, run_id, ws, effective_config, active_provider, resolved_key
    )
    return {
        "run_id": run_id,
        "batch_id": target_batch_id,
        "provider": active_provider,
        "model_name": effective_config.model_name,
        "status": "running",
        "total_questions": len(questions),
    }

@app.get("/api/evaluations")
def api_list_evaluations(authorization: str | None = Header(default=None)) -> list[dict[str, Any]]:
    ws = _resolve_workspace(authorization)
    all_runs = _list_workspace_runs(ws)
    return [
        {
            "run_id": r.run_id,
            "batch_id": r.batch_id,
            "provider": getattr(r, "provider", infer_provider(r.model_name)),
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
def api_get_evaluation(run_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    ws = _resolve_workspace(authorization)
    run_obj = _get_run_state(run_id, ws)
    if run_obj is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return run_obj.model_dump()

@app.get("/api/evaluations/{run_id}/export/csv")
def api_export_run_csv(
    run_id: str,
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> Response:
    ws = _resolve_workspace(authorization, token_query=token)
    run_obj = _get_run_state(run_id, ws)
    if run_obj is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    csv_text = export_run_csv(run_obj)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{run_id}.csv"'},
    )

@app.get("/api/evaluations/{run_id}/export/json")
def api_export_run_json(
    run_id: str,
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> Response:
    ws = _resolve_workspace(authorization, token_query=token)
    run_obj = _get_run_state(run_id, ws)
    if run_obj is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return Response(
        content=run_obj.model_dump_json(indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{run_id}.json"'},
    )

@app.get("/api/evaluations/{run_id}/export/report")
def api_export_run_report(
    run_id: str,
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> Response:
    ws = _resolve_workspace(authorization, token_query=token)
    run_obj = _get_run_state(run_id, ws)
    if run_obj is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    md = export_run_markdown_report(run_obj)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{run_id}_report.md"'},
    )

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
