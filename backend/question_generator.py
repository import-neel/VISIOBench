"""Automatic verifiable reasoning question generator for VISIOBENCH charts."""

from __future__ import annotations

from typing import Any
import numpy as np

from backend.models import DatasetRecord, QuestionCategory, QuestionItem


def _has_unique_extrema(values: list[float], pick_max: bool = True) -> bool:
    target = max(values) if pick_max else min(values)
    return sum(1 for v in values if abs(v - target) < 1e-9) == 1


def _find_unique_largest_increase(x_labels: list[str], values: list[float]) -> tuple[str, str] | None:
    increases = [
        (round(values[i + 1] - values[i], 4), x_labels[i], x_labels[i + 1])
        for i in range(len(values) - 1)
        if values[i + 1] > values[i]
    ]
    if not increases:
        return None
    max_inc = max(item[0] for item in increases)
    top = [item for item in increases if abs(item[0] - max_inc) < 1e-6]
    if len(top) != 1:
        return None
    return top[0][1], top[0][2]


def generate_questions_for_dataset(
    dataset: DatasetRecord,
    questions_per_chart: int = 4,
    seed: int | None = None,
) -> list[QuestionItem]:
    """Generate unambiguous, answerable questions across up to 5 reasoning categories."""
    rng = np.random.default_rng(seed if seed is not None else dataset.seed + 131)
    candidates: list[QuestionItem] = []

    ctype = dataset.chart_type
    x_labels = [str(x) for x in dataset.x_values]
    primary = dataset.series[0]
    unit_suffix = f" (in {dataset.unit})" if dataset.unit else ""

    def make_q(
        idx: int,
        category: QuestionCategory,
        text: str,
        answer_type: str,
        spec: dict[str, Any],
    ) -> QuestionItem:
        return QuestionItem(
            question_id=f"{dataset.chart_id}_q{idx}",
            chart_id=dataset.chart_id,
            batch_id=dataset.batch_id,
            chart_type=dataset.chart_type,
            complexity=dataset.complexity,
            category=category,
            question_text=text,
            answer_type=answer_type,  # type: ignore[arg-type]
            spec=spec,
        )

    # 1. max_min
    if ctype == "grouped_bar":
        target_series = dataset.series[int(rng.integers(0, len(dataset.series)))]
        pick_max = bool(rng.random() > 0.5)
        if _has_unique_extrema(target_series.values, pick_max=pick_max):
            adjective = "highest" if pick_max else "lowest"
            candidates.append(
                make_q(
                    1,
                    "max_min",
                    f"For series '{target_series.name}', which {dataset.x_label.lower()} has the {adjective} value?",
                    "label",
                    {"op": "extrema_label", "mode": "max" if pick_max else "min", "series": target_series.name},
                )
            )
    else:
        pick_max = bool(rng.random() > 0.5)
        if _has_unique_extrema(primary.values, pick_max=pick_max):
            adjective = "highest" if pick_max else "lowest"
            noun = "point" if ctype == "scatter" else dataset.x_label.lower()
            candidates.append(
                make_q(
                    1,
                    "max_min",
                    f"Which {noun} has the {adjective} {dataset.y_label if ctype == 'scatter' else 'value'}?",
                    "label",
                    {"op": "extrema_label", "mode": "max" if pick_max else "min", "series": primary.name},
                )
            )

    # 2. value_extraction
    if ctype == "grouped_bar":
        s = dataset.series[int(rng.integers(0, len(dataset.series)))]
        x_idx = int(rng.integers(0, len(x_labels)))
        x_key = x_labels[x_idx]
        candidates.append(
            make_q(
                2,
                "value_extraction",
                f"What is the value for '{x_key}' in series '{s.name}'{unit_suffix}?",
                "number",
                {"op": "value_at", "x": x_key, "series": s.name},
            )
        )
    elif ctype == "scatter":
        x_idx = int(rng.integers(0, len(x_labels)))
        pt = x_labels[x_idx]
        candidates.append(
            make_q(
                2,
                "value_extraction",
                f"What is the {dataset.y_label} value for point {pt}?",
                "number",
                {"op": "value_at", "x": pt, "series": primary.name},
            )
        )
    else:
        x_idx = int(rng.integers(0, len(x_labels)))
        x_key = x_labels[x_idx]
        candidates.append(
            make_q(
                2,
                "value_extraction",
                f"What value is shown for {dataset.x_label.lower()} '{x_key}'{unit_suffix}?",
                "number",
                {"op": "value_at", "x": x_key, "series": primary.name},
            )
        )

    # 3. comparison
    if len(x_labels) >= 2:
        if ctype == "grouped_bar":
            s = dataset.series[int(rng.integers(0, len(dataset.series)))]
            i1, i2 = rng.choice(len(x_labels), size=2, replace=False)
            k1, k2 = x_labels[int(i1)], x_labels[int(i2)]
            if abs(s.values[int(i1)] - s.values[int(i2)]) > 1e-6:
                ask_diff = bool(rng.random() > 0.45)
                if ask_diff:
                    candidates.append(
                        make_q(
                            3,
                            "comparison",
                            f"In series '{s.name}', what is the absolute difference between '{k1}' and '{k2}'{unit_suffix}?",
                            "number",
                            {"op": "abs_diff", "a": k1, "b": k2, "series": s.name},
                        )
                    )
                else:
                    candidates.append(
                        make_q(
                            3,
                            "comparison",
                            f"In series '{s.name}', which has a higher value: '{k1}' or '{k2}'?",
                            "label",
                            {"op": "compare_higher", "a": k1, "b": k2, "series": s.name},
                        )
                    )
        else:
            i1, i2 = rng.choice(len(x_labels), size=2, replace=False)
            k1, k2 = x_labels[int(i1)], x_labels[int(i2)]
            if abs(primary.values[int(i1)] - primary.values[int(i2)]) > 1e-6:
                ask_diff = bool(rng.random() > 0.45)
                if ask_diff:
                    candidates.append(
                        make_q(
                            3,
                            "comparison",
                            f"What is the absolute difference in value between '{k1}' and '{k2}'{unit_suffix}?",
                            "number",
                            {"op": "abs_diff", "a": k1, "b": k2, "series": primary.name},
                        )
                    )
                else:
                    candidates.append(
                        make_q(
                            3,
                            "comparison",
                            f"Which has a higher value: '{k1}' or '{k2}'?",
                            "label",
                            {"op": "compare_higher", "a": k1, "b": k2, "series": primary.name},
                        )
                    )

    # 4. aggregation
    if ctype == "pie":
        k_count = min(3, max(2, len(x_labels) - 1))
        chosen_idx = sorted([int(i) for i in rng.choice(len(x_labels), size=k_count, replace=False)])
        keys = [x_labels[i] for i in chosen_idx]
        joined = ", ".join(f"'{k}'" for k in keys)
        candidates.append(
            make_q(
                4,
                "aggregation",
                f"What is the combined percentage share of {joined}?",
                "number",
                {"op": "sum_selected", "keys": keys, "series": primary.name},
            )
        )
    elif ctype == "grouped_bar":
        s = dataset.series[int(rng.integers(0, len(dataset.series)))]
        ask_avg = bool(rng.random() > 0.5)
        if ask_avg:
            candidates.append(
                make_q(
                    4,
                    "aggregation",
                    f"What is the average value across all categories in series '{s.name}'{unit_suffix}?",
                    "number",
                    {"op": "mean_series", "series": s.name},
                )
            )
        else:
            candidates.append(
                make_q(
                    4,
                    "aggregation",
                    f"What is the total sum of all values in series '{s.name}'{unit_suffix}?",
                    "number",
                    {"op": "sum_series", "series": s.name},
                )
            )
    else:
        ask_avg = bool(rng.random() > 0.5)
        if ask_avg:
            candidates.append(
                make_q(
                    4,
                    "aggregation",
                    f"What is the average value across all {len(x_labels)} data points{unit_suffix}?",
                    "number",
                    {"op": "mean_series", "series": primary.name},
                )
            )
        else:
            subset_size = min(3, len(x_labels))
            chosen_idx = sorted([int(i) for i in rng.choice(len(x_labels), size=subset_size, replace=False)])
            keys = [x_labels[i] for i in chosen_idx]
            joined = ", ".join(f"'{k}'" for k in keys)
            candidates.append(
                make_q(
                    4,
                    "aggregation",
                    f"What is the total sum of values for {joined}{unit_suffix}?",
                    "number",
                    {"op": "sum_selected", "keys": keys, "series": primary.name},
                )
            )

    # 5. trend_interpretation (only when visually well-defined for the chart type)
    if ctype == "line":
        step_pair = _find_unique_largest_increase(x_labels, primary.values)
        if step_pair is not None and bool(rng.random() > 0.45):
            candidates.append(
                make_q(
                    5,
                    "trend_interpretation",
                    "Between which two consecutive periods is the largest single-step increase observed? (Answer as '<Period 1> to <Period 2>')",
                    "text",
                    {"op": "largest_step_increase", "series": primary.name},
                )
            )
        else:
            candidates.append(
                make_q(
                    5,
                    "trend_interpretation",
                    f"Comparing the starting point ({x_labels[0]}) to the ending point ({x_labels[-1]}), does the chart show an overall increasing or decreasing trend?",
                    "text",
                    {"op": "overall_trend", "series": primary.name},
                )
            )
    elif ctype == "scatter":
        r = abs(float(dataset.metadata.get("pearson_r", 0.0)))
        if r >= 0.45:
            candidates.append(
                make_q(
                    5,
                    "trend_interpretation",
                    f"Does the scatter plot show an overall positive or negative correlation between {dataset.x_label} and {dataset.y_label}?",
                    "text",
                    {"op": "scatter_correlation", "series": primary.name},
                )
            )
    elif ctype in ("bar", "grouped_bar") and len(x_labels) >= 3:
        # Add a second distinct comparison/ranking question if questions_per_chart needs extra coverage
        s = primary
        if _has_unique_extrema(s.values, pick_max=False) and not any(
            q.spec.get("mode") == "min" for q in candidates
        ):
            candidates.append(
                make_q(
                    5,
                    "max_min",
                    f"Which {dataset.x_label.lower()} has the lowest value{(' in series ' + repr(s.name)) if ctype == 'grouped_bar' else ''}?",
                    "label",
                    {"op": "extrema_label", "mode": "min", "series": s.name},
                )
            )

    # Extra fallback question if questions_per_chart > len(candidates)
    if len(candidates) < questions_per_chart and len(x_labels) >= 2:
        s = primary
        if not any(q.spec.get("op") == "range_span" for q in candidates):
            candidates.append(
                make_q(
                    len(candidates) + 1,
                    "comparison",
                    f"What is the range (maximum minus minimum value) across all shown values{(' in series ' + repr(s.name)) if ctype == 'grouped_bar' else ''}{unit_suffix}?",
                    "number",
                    {"op": "range_span", "series": s.name},
                )
            )

    # Re-number question IDs cleanly and trim to requested count
    selected = candidates[:questions_per_chart]
    for i, q in enumerate(selected, start=1):
        q.question_id = f"{dataset.chart_id}_q{i}"
    return selected
