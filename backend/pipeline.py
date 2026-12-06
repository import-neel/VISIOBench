"""End-to-end VISIOBENCH generation pipeline (datasets -> chart images -> questions -> ground truth)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.chart_generator import ChartTheme, render_chart_image
from backend.config import CHARTS_DIR, DATASETS_DIR, QUESTIONS_DIR
from backend.dataset_generator import generate_single_dataset
from backend.ground_truth import compute_ground_truth
from backend.models import (
    ChartType,
    ComplexityLevel,
    DatasetBatch,
    DatasetRecord,
    QuestionBundleItem,
)
from backend.question_generator import generate_questions_for_dataset
from backend.storage import save_batch


def generate_benchmark_batch(
    num_charts: int = 10,
    chart_types: list[ChartType] | None = None,
    num_points: int | None = None,
    complexity: ComplexityLevel = "medium",
    seed: int = 42,
    questions_per_chart: int = 4,
    chart_theme: ChartTheme = "publication_light",
    charts_dir: Path | None = None,
    datasets_dir: Path | None = None,
    questions_dir: Path | None = None,
    persist: bool = True,
) -> DatasetBatch:
    """Generate a reproducible batch of charts, PNGs, questions, and independent ground truth."""
    charts_dir = charts_dir or CHARTS_DIR
    datasets_dir = datasets_dir or DATASETS_DIR
    questions_dir = questions_dir or QUESTIONS_DIR
    active_types: list[ChartType] = chart_types or ["bar", "line", "grouped_bar", "pie", "scatter"]
    ts = datetime.now(timezone.utc)
    batch_id = f"batch_{ts.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

    datasets: list[DatasetRecord] = []
    questions: list[QuestionBundleItem] = []

    for idx in range(num_charts):
        ctype = active_types[idx % len(active_types)]
        chart_seed = seed + idx * 1009
        chart_id = f"{batch_id}_c{idx + 1:02d}_{ctype}"

        ds = generate_single_dataset(
            chart_id=chart_id,
            batch_id=batch_id,
            chart_type=ctype,
            complexity=complexity,
            seed=chart_seed,
            num_points=num_points,
        )
        img_path = render_chart_image(ds, output_dir=charts_dir, theme=chart_theme)
        ds.image_filename = img_path.name
        ds.image_path = f"data/generated_charts/{img_path.name}"
        datasets.append(ds)

        q_items = generate_questions_for_dataset(
            dataset=ds,
            questions_per_chart=questions_per_chart,
            seed=chart_seed + 77,
        )
        for q in q_items:
            gt = compute_ground_truth(ds, q)
            questions.append(QuestionBundleItem(question=q, ground_truth=gt))

    batch = DatasetBatch(
        batch_id=batch_id,
        created_at=ts.isoformat(),
        seed=seed,
        complexity=complexity,
        num_charts=len(datasets),
        num_points=num_points,
        chart_types=list(dict.fromkeys(active_types)),
        datasets=datasets,
        questions=questions,
    )

    if persist:
        save_batch(batch, datasets_dir=datasets_dir, questions_dir=questions_dir)

    return batch
