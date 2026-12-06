"""Tests for question generation and independent ground truth calculation."""

from __future__ import annotations

import numpy as np

from backend.dataset_generator import generate_single_dataset
from backend.ground_truth import compute_ground_truth
from backend.pipeline import generate_benchmark_batch
from backend.question_generator import generate_questions_for_dataset


def test_question_categories_coverage(tmp_path):
    batch = generate_benchmark_batch(
        num_charts=10,
        chart_types=["bar", "line", "grouped_bar", "pie", "scatter"],
        complexity="medium",
        seed=42,
        questions_per_chart=5,
        charts_dir=tmp_path / "charts",
        datasets_dir=tmp_path / "datasets",
        questions_dir=tmp_path / "questions",
        persist=True,
    )
    assert len(batch.datasets) == 10
    assert len(batch.questions) >= 40

    categories = {q.question.category for q in batch.questions}
    assert categories == {
        "max_min",
        "value_extraction",
        "comparison",
        "aggregation",
        "trend_interpretation",
    }

    # Ensure every PNG was written
    for ds in batch.datasets:
        assert (tmp_path / "charts" / ds.image_filename).exists()


def test_independent_ground_truth_accuracy():
    ds_bar = generate_single_dataset("gt_bar", "b_gt", "bar", "low", seed=99)
    qs = generate_questions_for_dataset(ds_bar, questions_per_chart=5)
    vals = ds_bar.series[0].values
    labels = [str(x) for x in ds_bar.x_values]

    for q in qs:
        gt = compute_ground_truth(ds_bar, q)
        assert gt.computation_trace
        op = q.spec["op"]
        if op == "extrema_label":
            idx = int(np.argmax(vals) if q.spec["mode"] == "max" else np.argmin(vals))
            assert gt.expected_answer == labels[idx]
        elif op == "value_at":
            idx = labels.index(q.spec["x"])
            assert float(gt.expected_answer) == vals[idx]
        elif op == "abs_diff":
            ia = labels.index(q.spec["a"])
            ib = labels.index(q.spec["b"])
            assert abs(float(gt.expected_answer) - abs(vals[ia] - vals[ib])) < 1e-6
        elif op == "compare_higher":
            ia = labels.index(q.spec["a"])
            ib = labels.index(q.spec["b"])
            assert gt.expected_answer == (q.spec["a"] if vals[ia] > vals[ib] else q.spec["b"])
        elif op == "mean_series":
            assert abs(float(gt.expected_answer) - float(np.mean(vals))) <= 0.01


def test_line_trend_ground_truth():
    ds_line = generate_single_dataset("gt_line", "b_gt", "line", "medium", seed=55)
    qs = generate_questions_for_dataset(ds_line, questions_per_chart=5)
    vals = ds_line.series[0].values
    for q in qs:
        gt = compute_ground_truth(ds_line, q)
        if q.spec["op"] == "overall_trend":
            expected_dir = "increasing" if vals[-1] > vals[0] else "decreasing"
            assert gt.expected_answer == expected_dir
        elif q.spec["op"] == "largest_step_increase":
            diffs = np.diff(vals)
            best_i = int(np.argmax(diffs))
            assert gt.expected_answer == f"{ds_line.x_values[best_i]} to {ds_line.x_values[best_i + 1]}"
