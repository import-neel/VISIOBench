"""Persistence and export helpers for datasets, questions, and benchmark runs."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.config import CHARTS_DIR, DATA_DIR, DATASETS_DIR, QUESTIONS_DIR, RESULTS_DIR
from backend.models import BenchmarkRun, DatasetBatch


@dataclass(frozen=True)
class WorkspacePaths:
    workspace_id: str
    charts_dir: Path
    datasets_dir: Path
    questions_dir: Path
    results_dir: Path

    def ensure_dirs(self) -> None:
        for d in (self.charts_dir, self.datasets_dir, self.questions_dir, self.results_dir):
            d.mkdir(parents=True, exist_ok=True)


def get_workspace_paths(user_id: int | None = None, data_dir: Path | None = None, results_dir: Path | None = None) -> WorkspacePaths:
    """Resolve isolated workspace directories per authenticated user, or root for guest."""
    if user_id is None:
        ws = WorkspacePaths(
            workspace_id="guest",
            charts_dir=CHARTS_DIR,
            datasets_dir=DATASETS_DIR,
            questions_dir=QUESTIONS_DIR,
            results_dir=results_dir or RESULTS_DIR,
        )
    else:
        base = (data_dir or DATA_DIR) / "workspaces" / f"user_{user_id}"
        ws = WorkspacePaths(
            workspace_id=f"user_{user_id}",
            charts_dir=base / "generated_charts",
            datasets_dir=base / "datasets",
            questions_dir=base / "questions",
            results_dir=base / "results",
        )
    ws.ensure_dirs()
    return ws


def reset_workspace_files(ws: WorkspacePaths) -> dict[str, int]:
    """Delete all generated charts, datasets, questions, and evaluation runs in a workspace."""
    charts_deleted = 0
    batches_deleted = 0
    runs_deleted = 0

    if ws.charts_dir.exists():
        for p in ws.charts_dir.glob("*.png"):
            p.unlink()
            charts_deleted += 1

    if ws.datasets_dir.exists():
        for p in ws.datasets_dir.glob("batch_*.json"):
            p.unlink()
            batches_deleted += 1
        for p in ws.datasets_dir.glob("*.csv"):
            p.unlink()

    if ws.questions_dir.exists():
        for p in ws.questions_dir.glob("*.json"):
            p.unlink()

    if ws.results_dir.exists():
        for ext in ("*.json", "*.csv", "*.md"):
            for p in ws.results_dir.glob(ext):
                p.unlink()
                if ext == "*.json":
                    runs_deleted += 1

    return {
        "charts_deleted": charts_deleted,
        "batches_deleted": batches_deleted,
        "runs_deleted": runs_deleted,
    }


def save_batch(
    batch: DatasetBatch,
    datasets_dir: Path | None = None,
    questions_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Persist dataset batch metadata/records and question+ground-truth bundles."""
    datasets_dir = datasets_dir or DATASETS_DIR
    questions_dir = questions_dir or QUESTIONS_DIR
    datasets_dir.mkdir(parents=True, exist_ok=True)
    questions_dir.mkdir(parents=True, exist_ok=True)

    ds_payload = {
        "batch_id": batch.batch_id,
        "created_at": batch.created_at,
        "seed": batch.seed,
        "complexity": batch.complexity,
        "num_charts": batch.num_charts,
        "num_points": batch.num_points,
        "chart_types": batch.chart_types,
        "datasets": [d.model_dump() for d in batch.datasets],
    }
    ds_path = datasets_dir / f"{batch.batch_id}.json"
    ds_path.write_text(json.dumps(ds_payload, indent=2), encoding="utf-8")

    q_payload = {
        "batch_id": batch.batch_id,
        "created_at": batch.created_at,
        "questions": [q.model_dump() for q in batch.questions],
    }
    q_path = questions_dir / f"{batch.batch_id}.json"
    q_path.write_text(json.dumps(q_payload, indent=2), encoding="utf-8")

    # Also write a flattened CSV of chart records for easy inspection
    csv_path = datasets_dir / f"{batch.batch_id}_summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["chart_id", "chart_type", "complexity", "title", "x_label", "y_label", "unit", "seed", "image_filename"])
        for d in batch.datasets:
            writer.writerow([d.chart_id, d.chart_type, d.complexity, d.title, d.x_label, d.y_label, d.unit, d.seed, d.image_filename])

    return ds_path, q_path


def list_batches(
    datasets_dir: Path | None = None,
    questions_dir: Path | None = None,
) -> list[DatasetBatch]:
    """Load all persisted dataset batches newest-first."""
    datasets_dir = datasets_dir or DATASETS_DIR
    questions_dir = questions_dir or QUESTIONS_DIR
    if not datasets_dir.exists():
        return []
    batches: list[DatasetBatch] = []
    for ds_file in sorted(datasets_dir.glob("batch_*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        q_file = questions_dir / ds_file.name
        ds_data = json.loads(ds_file.read_text(encoding="utf-8"))
        q_data = json.loads(q_file.read_text(encoding="utf-8")) if q_file.exists() else {"questions": []}
        merged = {**ds_data, "questions": q_data.get("questions", [])}
        batches.append(DatasetBatch.model_validate(merged))
    return batches


def load_batch(
    batch_id: str,
    datasets_dir: Path | None = None,
    questions_dir: Path | None = None,
) -> DatasetBatch | None:
    datasets_dir = datasets_dir or DATASETS_DIR
    questions_dir = questions_dir or QUESTIONS_DIR
    ds_file = datasets_dir / f"{batch_id}.json"
    if not ds_file.exists():
        return None
    q_file = questions_dir / f"{batch_id}.json"
    ds_data = json.loads(ds_file.read_text(encoding="utf-8"))
    q_data = json.loads(q_file.read_text(encoding="utf-8")) if q_file.exists() else {"questions": []}
    return DatasetBatch.model_validate({**ds_data, "questions": q_data.get("questions", [])})


def save_run(run: BenchmarkRun, results_dir: Path | None = None) -> Path:
    results_dir = results_dir or RESULTS_DIR
    results_dir.mkdir(parents=True, exist_ok=True)
    out = results_dir / f"{run.run_id}.json"
    out.write_text(json.dumps(run.model_dump(), indent=2), encoding="utf-8")
    return out


def list_runs(results_dir: Path | None = None) -> list[BenchmarkRun]:
    results_dir = results_dir or RESULTS_DIR
    if not results_dir.exists():
        return []
    runs: list[BenchmarkRun] = []
    for f in sorted(results_dir.glob("run_*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        runs.append(BenchmarkRun.model_validate_json(f.read_text(encoding="utf-8")))
    return runs


def load_run(run_id: str, results_dir: Path | None = None) -> BenchmarkRun | None:
    results_dir = results_dir or RESULTS_DIR
    path = results_dir / f"{run_id}.json"
    if not path.exists():
        return None
    return BenchmarkRun.model_validate_json(path.read_text(encoding="utf-8"))


def export_run_csv(run: BenchmarkRun) -> str:
    """Serialize a BenchmarkRun's per-question evaluation rows as CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "run_id",
            "model_name",
            "question_id",
            "chart_id",
            "chart_type",
            "complexity",
            "category",
            "question_text",
            "expected_answer",
            "parsed_model_answer",
            "status",
            "is_correct",
            "latency_ms",
            "failure_type",
            "mismatch_reason",
            "error_message",
            "raw_model_response",
        ]
    )
    for r in run.results:
        writer.writerow(
            [
                run.run_id,
                run.model_name,
                r.question_id,
                r.chart_id,
                r.chart_type,
                r.complexity,
                r.category,
                r.question_text,
                r.expected_answer,
                r.parsed_model_answer,
                r.status,
                r.is_correct,
                r.latency_ms,
                r.failure_type or "",
                r.mismatch_reason or "",
                r.error_message or "",
                r.raw_model_response,
            ]
        )
    return buf.getvalue()


def export_run_markdown_report(run: BenchmarkRun) -> str:
    """Generate a reproducible Markdown benchmark summary report from real run results."""
    m = run.metrics
    lines = [
        f"# VISIOBENCH Evaluation Report — `{run.run_id}`",
        "",
        f"- **Model:** `{run.model_name}`",
        f"- **Batch ID:** `{run.batch_id}`",
        f"- **Status:** `{run.status}`",
        f"- **Started:** {run.created_at}",
        f"- **Completed:** {run.completed_at or 'N/A'}",
        "",
        "## Summary Metrics",
        "",
    ]
    if m is None:
        lines.append("Metrics unavailable.")
        return "\n".join(lines)

    acc_str = f"{m.overall_accuracy:.2f}%" if m.overall_accuracy is not None else "N/A (no valid evaluated responses)"
    lat_avg = f"{m.avg_latency_ms:.1f} ms" if m.avg_latency_ms is not None else "N/A"
    lat_min = f"{m.min_latency_ms:.1f} ms" if m.min_latency_ms is not None else "N/A"
    lat_max = f"{m.max_latency_ms:.1f} ms" if m.max_latency_ms is not None else "N/A"

    lines.extend(
        [
            f"- **Overall Accuracy (Valid Responses):** {acc_str}",
            f"- **Total Questions:** {m.total_questions}",
            f"- **Evaluated Valid:** {m.evaluated_valid} (Correct: {m.correct_count}, Incorrect: {m.incorrect_count})",
            f"- **API Errors (Excluded from Accuracy):** {m.api_error_count}",
            f"- **Missing Responses:** {m.missing_response_count}",
            f"- **Average / Min / Max Latency:** {lat_avg} / {lat_min} / {lat_max}",
            "",
            "## Accuracy by Question Category",
            "",
            "| Category | Total | Valid | Correct | Incorrect | API Errors | Accuracy | Avg Latency (ms) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in m.by_category:
        a = f"{row.accuracy:.2f}%" if row.accuracy is not None else "N/A"
        l = f"{row.avg_latency_ms:.1f}" if row.avg_latency_ms is not None else "N/A"
        lines.append(
            f"| {row.category} | {row.total} | {row.evaluated} | {row.correct} | {row.incorrect} | {row.api_errors} | {a} | {l} |"
        )

    lines.extend(
        [
            "",
            "## Accuracy by Chart Type",
            "",
            "| Chart Type | Total | Valid | Correct | Incorrect | API Errors | Accuracy | Avg Latency (ms) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in m.by_chart_type:
        a = f"{row.accuracy:.2f}%" if row.accuracy is not None else "N/A"
        l = f"{row.avg_latency_ms:.1f}" if row.avg_latency_ms is not None else "N/A"
        lines.append(
            f"| {row.chart_type} | {row.total} | {row.evaluated} | {row.correct} | {row.incorrect} | {row.api_errors} | {a} | {l} |"
        )

    lines.extend(["", "## Observed Failure Patterns", ""])
    if not m.failure_patterns:
        lines.append("No incorrect reasoning answers observed in this run.")
    else:
        for fp in m.failure_patterns:
            lines.append(f"- **{fp.pattern}** ({fp.count}): {fp.description} Examples: `{', '.join(fp.example_question_ids)}`")

    return "\n".join(lines)


def export_batch_zip(
    batch: DatasetBatch,
    charts_dir: Path = CHARTS_DIR,
) -> bytes:
    """Create an in-memory ZIP archive containing dataset JSON, questions JSON, CSV, and PNG charts."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{batch.batch_id}_datasets.json", json.dumps([d.model_dump() for d in batch.datasets], indent=2))
        zf.writestr(f"{batch.batch_id}_questions.json", json.dumps([q.model_dump() for q in batch.questions], indent=2))
        for ds in batch.datasets:
            img_path = charts_dir / (ds.image_filename or f"{ds.chart_id}.png")
            if img_path.exists():
                zf.write(img_path, arcname=f"charts/{img_path.name}")
    return buf.getvalue()
