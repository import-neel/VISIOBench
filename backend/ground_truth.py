"""Independent ground-truth computation directly from structured chart datasets.

This module uses Pandas and NumPy exclusively on the stored structured dataset.
It never calls any AI model.
"""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd

from backend.models import DatasetRecord, GroundTruthRecord, QuestionItem


def _dataset_to_dataframe(dataset: DatasetRecord) -> pd.DataFrame:
    data: dict[str, Any] = {"__x__": [str(x) for x in dataset.x_values]}
    for s in dataset.series:
        data[s.name] = [float(v) for v in s.values]
    return pd.DataFrame(data)


def _fmt_number(val: float, prefer_int: bool = False) -> str:
    if prefer_int or abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{round(val, 2):.2f}".rstrip("0").rstrip(".")


def compute_ground_truth(dataset: DatasetRecord, question: QuestionItem) -> GroundTruthRecord:
    """Independently calculate expected answer and computation trace from structured data."""
    df = _dataset_to_dataframe(dataset)
    spec = question.spec
    op = spec["op"]
    series_name = spec.get("series", dataset.series[0].name)

    if series_name not in df.columns:
        raise ValueError(f"Series '{series_name}' not found in dataset {dataset.chart_id}")

    s_vals = df[series_name].astype(float)
    x_labels = df["__x__"].tolist()
    is_high = dataset.complexity == "high"
    base_tol = 0.25 if is_high else 0.5
    rel_tol = 0.015

    expected: str | float | int
    canonical_display: str
    aliases: list[str] = []
    trace: str
    relevant_data: dict[str, Any] = {"series": series_name}
    tolerance = 0.0
    relative_tolerance = 0.0

    if op == "extrema_label":
        mode = spec["mode"]
        idx = int(s_vals.idxmax() if mode == "max" else s_vals.idxmin())
        label = str(x_labels[idx])
        val = float(s_vals.iloc[idx])
        expected = label
        canonical_display = label
        trace = f"{mode}({series_name}) = {_fmt_number(val)} at '{label}'"
        relevant_data["all_pairs"] = dict(zip(x_labels, [float(v) for v in s_vals]))
        relevant_data["extrema_value"] = val

    elif op == "value_at":
        x_key = str(spec["x"])
        row = df[df["__x__"] == x_key]
        if row.empty:
            raise ValueError(f"Key '{x_key}' not found in dataset {dataset.chart_id}")
        val = float(row[series_name].iloc[0])
        expected = round(val, 2)
        canonical_display = _fmt_number(val, prefer_int=not is_high)
        tolerance = base_tol
        relative_tolerance = rel_tol
        trace = f"lookup(x='{x_key}', series='{series_name}') = {canonical_display}"
        relevant_data["x"] = x_key
        relevant_data["value"] = val

    elif op == "abs_diff":
        a_key, b_key = str(spec["a"]), str(spec["b"])
        va = float(df.loc[df["__x__"] == a_key, series_name].iloc[0])
        vb = float(df.loc[df["__x__"] == b_key, series_name].iloc[0])
        diff = round(abs(va - vb), 2)
        expected = diff
        canonical_display = _fmt_number(diff, prefer_int=not is_high and abs(diff - round(diff)) < 1e-6)
        tolerance = max(base_tol, 0.5)
        relative_tolerance = 0.02
        trace = f"|{a_key}({_fmt_number(va)}) - {b_key}({_fmt_number(vb)})| = {canonical_display}"
        relevant_data.update({"a": a_key, "a_val": va, "b": b_key, "b_val": vb})

    elif op == "compare_higher":
        a_key, b_key = str(spec["a"]), str(spec["b"])
        va = float(df.loc[df["__x__"] == a_key, series_name].iloc[0])
        vb = float(df.loc[df["__x__"] == b_key, series_name].iloc[0])
        winner = a_key if va > vb else b_key
        expected = winner
        canonical_display = winner
        trace = f"compare({a_key}={_fmt_number(va)}, {b_key}={_fmt_number(vb)}) -> '{winner}'"
        relevant_data.update({"a": a_key, "a_val": va, "b": b_key, "b_val": vb})

    elif op == "sum_selected":
        keys = [str(k) for k in spec["keys"]]
        sub = df[df["__x__"].isin(keys)][series_name].astype(float)
        total = round(float(sub.sum()), 2)
        expected = total
        canonical_display = _fmt_number(total, prefer_int=not is_high and abs(total - round(total)) < 1e-6)
        tolerance = max(base_tol, 0.6)
        relative_tolerance = 0.02
        parts = [f"{k}({_fmt_number(float(df.loc[df['__x__'] == k, series_name].iloc[0]))})" for k in keys]
        trace = f"sum({' + '.join(parts)}) = {canonical_display}"
        relevant_data["selected"] = {k: float(df.loc[df["__x__"] == k, series_name].iloc[0]) for k in keys}

    elif op == "sum_series":
        total = round(float(s_vals.sum()), 2)
        expected = total
        canonical_display = _fmt_number(total, prefer_int=not is_high and abs(total - round(total)) < 1e-6)
        tolerance = max(1.0, 0.02 * abs(total))
        relative_tolerance = 0.02
        trace = f"sum({series_name}, n={len(s_vals)}) = {canonical_display}"
        relevant_data["values"] = [float(v) for v in s_vals]

    elif op == "mean_series":
        avg = round(float(s_vals.mean()), 2)
        expected = avg
        canonical_display = _fmt_number(avg)
        tolerance = 0.6
        relative_tolerance = 0.02
        trace = f"mean({series_name}, sum={_fmt_number(float(s_vals.sum()))}, n={len(s_vals)}) = {canonical_display}"
        relevant_data["values"] = [float(v) for v in s_vals]

    elif op == "range_span":
        v_max = float(s_vals.max())
        v_min = float(s_vals.min())
        span = round(v_max - v_min, 2)
        expected = span
        canonical_display = _fmt_number(span, prefer_int=not is_high and abs(span - round(span)) < 1e-6)
        tolerance = 0.6
        relative_tolerance = 0.02
        trace = f"max({_fmt_number(v_max)}) - min({_fmt_number(v_min)}) = {canonical_display}"
        relevant_data.update({"max": v_max, "min": v_min})

    elif op == "largest_step_increase":
        diffs = np.diff(s_vals.to_numpy())
        best_idx = int(np.argmax(diffs))
        start_lbl = str(x_labels[best_idx])
        end_lbl = str(x_labels[best_idx + 1])
        best_inc = round(float(diffs[best_idx]), 2)
        canonical = f"{start_lbl} to {end_lbl}"
        expected = canonical
        canonical_display = canonical
        aliases = [
            f"{start_lbl} to {end_lbl}",
            f"{start_lbl}-{end_lbl}",
            f"{start_lbl} - {end_lbl}",
            f"{start_lbl}->{end_lbl}",
            f"{start_lbl} -> {end_lbl}",
            f"between {start_lbl} and {end_lbl}",
            f"{start_lbl} and {end_lbl}",
        ]
        trace = (
            f"max consecutive diff = +{_fmt_number(best_inc)} "
            f"from '{start_lbl}' ({_fmt_number(float(s_vals.iloc[best_idx]))}) "
            f"to '{end_lbl}' ({_fmt_number(float(s_vals.iloc[best_idx + 1]))})"
        )
        relevant_data.update({"interval": canonical, "increase": best_inc})

    elif op == "overall_trend":
        start_v = float(s_vals.iloc[0])
        end_v = float(s_vals.iloc[-1])
        trend = "increasing" if end_v > start_v else "decreasing"
        expected = trend
        canonical_display = trend
        aliases = (
            ["increasing", "increase", "upward", "upward trend", "rising", "growth", "grew"]
            if trend == "increasing"
            else ["decreasing", "decrease", "downward", "downward trend", "falling", "declining", "declined"]
        )
        trace = (
            f"end({x_labels[-1]}={_fmt_number(end_v)}) - "
            f"start({x_labels[0]}={_fmt_number(start_v)}) = "
            f"{_fmt_number(end_v - start_v)} -> '{trend}'"
        )
        relevant_data.update({"start": start_v, "end": end_v})

    elif op == "scatter_correlation":
        x_coords = np.asarray(dataset.metadata["x_coords"], dtype=float)
        y_coords = s_vals.to_numpy(dtype=float)
        r = float(np.corrcoef(x_coords, y_coords)[0, 1])
        corr = "positive" if r >= 0 else "negative"
        expected = corr
        canonical_display = corr
        aliases = (
            ["positive", "positive correlation", "positively correlated", "upward", "direct"]
            if corr == "positive"
            else ["negative", "negative correlation", "negatively correlated", "downward", "inverse"]
        )
        trace = f"pearson_r(x, y) = {r:.3f} -> '{corr}'"
        relevant_data["pearson_r"] = round(r, 3)

    else:
        raise ValueError(f"Unsupported ground-truth operation: {op}")

    return GroundTruthRecord(
        question_id=question.question_id,
        chart_id=dataset.chart_id,
        category=question.category,
        question_text=question.question_text,
        answer_type=question.answer_type,
        expected_answer=expected,
        canonical_display=canonical_display,
        unit=dataset.unit,
        tolerance=tolerance,
        relative_tolerance=relative_tolerance,
        acceptable_aliases=aliases,
        computation_trace=trace,
        relevant_data=relevant_data,
    )
