"""Reproducible synthetic chart dataset generator built with NumPy and Pandas."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import numpy as np
import pandas as pd

from backend.models import ChartType, ComplexityLevel, DatasetRecord, SeriesData

_BAR_DOMAINS = [
    {
        "title": "Regional Quarterly Revenue",
        "x_label": "Region",
        "y_label": "Revenue ($M)",
        "unit": "$M",
        "labels": ["North", "South", "East", "West", "Central", "Coastal", "Highland", "Metro", "Valley", "Plains", "Delta", "Summit"],
        "series_names": ["FY25", "FY26", "Target"],
    },
    {
        "title": "Product Line Throughput",
        "x_label": "Product Tier",
        "y_label": "Throughput (k ops/s)",
        "unit": "k",
        "labels": ["Core", "Pro", "Edge", "Cloud", "Vision", "Pulse", "Nova", "Grid", "Apex", "Studio", "Mesh", "Link"],
        "series_names": ["Cluster A", "Cluster B", "Baseline"],
    },
    {
        "title": "Department Operating Allocation",
        "x_label": "Department",
        "y_label": "Allocation ($K)",
        "unit": "$K",
        "labels": ["R&D", "Infra", "Design", "Ops", "Sales", "Support", "Security", "Data", "Legal", "Growth", "QA", "Mobile"],
        "series_names": ["H1 Spend", "H2 Spend", "Forecast"],
    },
    {
        "title": "Benchmark Model Latency Comparison",
        "x_label": "Architecture",
        "y_label": "Latency (ms)",
        "unit": "ms",
        "labels": ["Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta", "Theta", "Iota", "Kappa", "Lambda", "Sigma"],
        "series_names": ["FP16", "INT8", "FP32"],
    },
]

_LINE_DOMAINS = [
    {
        "title": "Monthly Active Inference Volume",
        "x_label": "Month",
        "y_label": "Requests (M)",
        "unit": "M",
        "labels": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "series_names": ["Production"],
    },
    {
        "title": "Monthly Energy Consumption Index",
        "x_label": "Month",
        "y_label": "Consumption (MWh)",
        "unit": "MWh",
        "labels": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "series_names": ["Grid Load"],
    },
    {
        "title": "Quarterly Platform Retention",
        "x_label": "Quarter",
        "y_label": "Retention (%)",
        "unit": "%",
        "labels": ["Q1'24", "Q2'24", "Q3'24", "Q4'24", "Q1'25", "Q2'25", "Q3'25", "Q4'25", "Q1'26", "Q2'26", "Q3'26", "Q4'26"],
        "series_names": ["Cohort A"],
    },
    {
        "title": "Weekly System Accuracy Progression",
        "x_label": "Week",
        "y_label": "Accuracy (%)",
        "unit": "%",
        "labels": ["W1", "W2", "W3", "W4", "W5", "W6", "W7", "W8", "W9", "W10", "W11", "W12"],
        "series_names": ["Validation"],
    },
]

_PIE_DOMAINS = [
    {
        "title": "Cloud Compute Budget Share",
        "x_label": "Workload",
        "y_label": "Share (%)",
        "unit": "%",
        "labels": ["Training", "Inference", "Storage", "Networking", "Monitoring", "Evaluation", "Backup", "Security"],
    },
    {
        "title": "Traffic Acquisition Channels",
        "x_label": "Channel",
        "y_label": "Share (%)",
        "unit": "%",
        "labels": ["Organic", "Direct", "Referral", "Partner", "Docs", "Community", "Events", "Paid"],
    },
    {
        "title": "Renewable Power Generation Mix",
        "x_label": "Source",
        "y_label": "Share (%)",
        "unit": "%",
        "labels": ["Solar", "Wind", "Hydro", "Geothermal", "Biomass", "Nuclear", "Storage", "Other"],
    },
]

_SCATTER_DOMAINS = [
    {
        "title": "Model Parameter Scale vs. Benchmark Score",
        "x_label": "Compute Budget (FLOPs index)",
        "y_label": "Benchmark Score (%)",
        "unit": "%",
    },
    {
        "title": "Training Epochs vs. Validation Accuracy",
        "x_label": "Training Epochs",
        "y_label": "Validation Accuracy (%)",
        "unit": "%",
    },
    {
        "title": "Batch Concurrency vs. Error Rate",
        "x_label": "Concurrency Level",
        "y_label": "Error Rate (%)",
        "unit": "%",
    },
]


def _default_point_count(
    chart_type: ChartType,
    complexity: ComplexityLevel,
    requested_points: int | None,
    rng: np.random.Generator,
) -> int:
    if requested_points is not None:
        if chart_type == "pie":
            return int(np.clip(requested_points, 3, 7))
        if chart_type == "grouped_bar":
            return int(np.clip(requested_points, 3, 8))
        return int(np.clip(requested_points, 3, 12))

    if chart_type == "pie":
        bounds = {"low": (4, 5), "medium": (5, 6), "high": (6, 7)}[complexity]
    elif chart_type == "grouped_bar":
        bounds = {"low": (3, 4), "medium": (4, 6), "high": (5, 7)}[complexity]
    else:
        bounds = {"low": (4, 5), "medium": (6, 8), "high": (8, 11)}[complexity]
    return int(rng.integers(bounds[0], bounds[1] + 1))


def _unique_values(
    n: int,
    complexity: ComplexityLevel,
    rng: np.random.Generator,
    low: int = 15,
    high: int = 95,
) -> list[float]:
    """Generate n strictly distinct values matching complexity precision."""
    if complexity == "low":
        candidates = np.arange(low, high + 1, 5)
        if len(candidates) < n:
            candidates = np.arange(low, high + 1, 2)
        chosen = rng.choice(candidates, size=n, replace=False)
        return [float(int(v)) for v in chosen]

    if complexity == "medium":
        candidates = np.arange(low, high * 2 + 1, 1)
        chosen = rng.choice(candidates, size=n, replace=False)
        return [float(int(v)) for v in chosen]

    # high complexity: 1 decimal place with strict uniqueness and close neighbors
    base = np.round(rng.uniform(low * 1.2, high * 3.0, size=n * 3), 1)
    unique_vals: list[float] = []
    seen = set()
    for val in base:
        fval = float(round(float(val), 1))
        if fval not in seen:
            seen.add(fval)
            unique_vals.append(fval)
        if len(unique_vals) == n:
            break
    while len(unique_vals) < n:
        candidate = float(round(float(rng.uniform(low, high * 3)), 1))
        if candidate not in seen:
            seen.add(candidate)
            unique_vals.append(candidate)
    return unique_vals


def _ensure_unique_step_increases(values: list[float], complexity: ComplexityLevel) -> list[float]:
    """Adjust line series slightly if consecutive positive diffs tie."""
    step = 1.0 if complexity != "high" else 0.2
    arr = list(values)
    for _ in range(10):
        pos_diffs = [
            round(arr[i + 1] - arr[i], 2)
            for i in range(len(arr) - 1)
            if arr[i + 1] > arr[i]
        ]
        if len(pos_diffs) == len(set(pos_diffs)):
            break
        # Bump largest duplicate index cleanly
        seen: dict[float, int] = {}
        for i in range(len(arr) - 1):
            d = round(arr[i + 1] - arr[i], 2)
            if d > 0:
                if d in seen:
                    arr[i + 1] = round(arr[i + 1] + step * (i + 1), 1 if complexity == "high" else 0)
                else:
                    seen[d] = i
    # Guarantee all point values remain distinct
    for i in range(len(arr)):
        while arr.count(arr[i]) > 1:
            arr[i] = round(arr[i] + step, 1 if complexity == "high" else 0)
    return [float(v) for v in arr]


def _generate_line_values(
    n: int,
    complexity: ComplexityLevel,
    rng: np.random.Generator,
    is_percent: bool = False,
) -> tuple[list[float], str]:
    direction = str(rng.choice(["increasing", "decreasing"]))
    if complexity == "low":
        start = float(int(rng.integers(20, 40)) // 5 * 5)
        deltas = rng.choice([5, 10, 15, -5], size=n - 1, p=[0.4, 0.35, 0.15, 0.10])
        if direction == "decreasing":
            start = float(int(rng.integers(75, 95)) // 5 * 5)
            deltas = -deltas
        vals = [start]
        for d in deltas:
            nxt = max(10.0, vals[-1] + float(d))
            vals.append(nxt)
    elif complexity == "medium":
        lo, hi = (18, 92) if is_percent else (25, 110)
        trend = np.linspace(lo, hi, n) if direction == "increasing" else np.linspace(hi, lo, n)
        noise = rng.integers(-8, 9, size=n)
        vals = [float(max(8, int(round(t + e)))) for t, e in zip(trend, noise)]
    else:
        lo, hi = (15.0, 94.0) if is_percent else (35.0, 210.0)
        trend = np.linspace(lo, hi, n) if direction == "increasing" else np.linspace(hi, lo, n)
        noise = rng.uniform(-7.0 if is_percent else -22.0, 7.0 if is_percent else 22.0, size=n)
        vals = [float(round(max(10.0, t + e), 1)) for t, e in zip(trend, noise)]

    # Ensure clear overall direction between endpoints (>= 15% of span)
    span = max(vals) - min(vals)
    min_gap = max(10.0, 0.25 * span)
    if direction == "increasing" and vals[-1] - vals[0] < min_gap:
        vals[-1] = round(vals[0] + min_gap + (5.0 if complexity != "high" else 4.3), 1 if complexity == "high" else 0)
    elif direction == "decreasing" and vals[0] - vals[-1] < min_gap:
        vals[0] = round(vals[-1] + min_gap + (5.0 if complexity != "high" else 4.3), 1 if complexity == "high" else 0)

    vals = _ensure_unique_step_increases(vals, complexity)
    if is_percent:
        max_val = max(vals)
        if max_val > 99.0:
            scale = 98.0 / max_val
            vals = [round(v * scale, 1 if complexity == "high" else 0) for v in vals]
            vals = _ensure_unique_step_increases(vals, complexity)
            # Final cap under 100
            vals = [min(99.5, v) for v in vals]
    actual_dir = "increasing" if vals[-1] > vals[0] else "decreasing"
    return vals, actual_dir


def _generate_pie_shares(
    n: int,
    complexity: ComplexityLevel,
    rng: np.random.Generator,
) -> list[float]:
    """Generate strictly unique percentage slices summing exactly to 100."""
    for _ in range(50):
        raw = rng.dirichlet(np.ones(n) * 3.5) * 100.0
        if complexity == "high":
            rounded = [round(float(x), 1) for x in raw]
            diff = round(100.0 - sum(rounded), 1)
            rounded[0] = round(rounded[0] + diff, 1)
        else:
            rounded = [float(int(round(x))) for x in raw]
            diff = int(100 - sum(rounded))
            rounded[0] += diff
        if min(rounded) >= 6.0 and len(set(rounded)) == n:
            return rounded

    # Deterministic fallback if random draw had ties
    base = [float(x) for x in range(10, 10 + n)]
    scale = 100.0 / sum(base)
    vals = [round(b * scale, 1 if complexity == "high" else 0) for b in base]
    vals[-1] = round(100.0 - sum(vals[:-1]), 1 if complexity == "high" else 0)
    return vals


def generate_single_dataset(
    chart_id: str,
    batch_id: str,
    chart_type: ChartType,
    complexity: ComplexityLevel,
    seed: int,
    num_points: int | None = None,
) -> DatasetRecord:
    """Generate one structured dataset for the requested chart type and complexity."""
    rng = np.random.default_rng(seed)
    n = _default_point_count(chart_type, complexity, num_points, rng)
    now_iso = datetime.now(timezone.utc).isoformat()
    metadata: dict[str, Any] = {
        "num_points": n,
        "has_decimals": complexity == "high",
        "has_value_labels": True,
    }

    if chart_type == "bar":
        domain = _BAR_DOMAINS[int(rng.integers(0, len(_BAR_DOMAINS)))]
        labels = list(domain["labels"][:n])
        values = _unique_values(n, complexity, rng, low=20, high=95)
        series = [SeriesData(name=domain["series_names"][0], values=values)]
        df = pd.DataFrame({domain["x_label"]: labels, domain["y_label"]: values})
        return DatasetRecord(
            chart_id=chart_id,
            batch_id=batch_id,
            chart_type="bar",
            complexity=complexity,
            seed=seed,
            title=domain["title"],
            x_label=domain["x_label"],
            y_label=domain["y_label"],
            unit=domain["unit"],
            x_values=labels,
            series=series,
            records=df.to_dict(orient="records"),
            metadata=metadata,
            created_at=now_iso,
        )

    if chart_type == "grouped_bar":
        domain = _BAR_DOMAINS[int(rng.integers(0, len(_BAR_DOMAINS)))]
        labels = list(domain["labels"][:n])
        num_series = 2 if complexity == "low" else (2 if complexity == "medium" else 3)
        series_list: list[SeriesData] = []
        df_dict: dict[str, Any] = {domain["x_label"]: labels}
        used_all: set[float] = set()
        for s_idx in range(num_series):
            s_name = domain["series_names"][s_idx]
            vals = _unique_values(n, complexity, rng, low=20 + s_idx * 3, high=95)
            # Ensure distinct values within and across series to keep extrema unambiguous
            for i in range(len(vals)):
                step = 0.3 if complexity == "high" else 1.0
                while vals[i] in used_all or vals.count(vals[i]) > 1:
                    vals[i] = round(vals[i] + step, 1 if complexity == "high" else 0)
                used_all.add(vals[i])
            series_list.append(SeriesData(name=s_name, values=vals))
            df_dict[s_name] = vals
        df = pd.DataFrame(df_dict)
        metadata["num_series"] = num_series
        return DatasetRecord(
            chart_id=chart_id,
            batch_id=batch_id,
            chart_type="grouped_bar",
            complexity=complexity,
            seed=seed,
            title=f"{domain['title']} (Grouped)",
            x_label=domain["x_label"],
            y_label=domain["y_label"],
            unit=domain["unit"],
            x_values=labels,
            series=series_list,
            records=df.to_dict(orient="records"),
            metadata=metadata,
            created_at=now_iso,
        )

    if chart_type == "line":
        domain = _LINE_DOMAINS[int(rng.integers(0, len(_LINE_DOMAINS)))]
        labels = list(domain["labels"][:n])
        values, trend_dir = _generate_line_values(
            n, complexity, rng, is_percent=(domain["unit"] == "%")
        )
        series = [SeriesData(name=domain["series_names"][0], values=values)]
        df = pd.DataFrame({domain["x_label"]: labels, domain["y_label"]: values})
        metadata["trend_direction"] = trend_dir
        return DatasetRecord(
            chart_id=chart_id,
            batch_id=batch_id,
            chart_type="line",
            complexity=complexity,
            seed=seed,
            title=domain["title"],
            x_label=domain["x_label"],
            y_label=domain["y_label"],
            unit=domain["unit"],
            x_values=labels,
            series=series,
            records=df.to_dict(orient="records"),
            metadata=metadata,
            created_at=now_iso,
        )

    if chart_type == "pie":
        domain = _PIE_DOMAINS[int(rng.integers(0, len(_PIE_DOMAINS)))]
        labels = list(domain["labels"][:n])
        values = _generate_pie_shares(n, complexity, rng)
        series = [SeriesData(name="Share", values=values)]
        df = pd.DataFrame({domain["x_label"]: labels, domain["y_label"]: values})
        return DatasetRecord(
            chart_id=chart_id,
            batch_id=batch_id,
            chart_type="pie",
            complexity=complexity,
            seed=seed,
            title=domain["title"],
            x_label=domain["x_label"],
            y_label=domain["y_label"],
            unit=domain["unit"],
            x_values=labels,
            series=series,
            records=df.to_dict(orient="records"),
            metadata=metadata,
            created_at=now_iso,
        )

    # Scatter plot
    domain = _SCATTER_DOMAINS[int(rng.integers(0, len(_SCATTER_DOMAINS)))]
    point_labels = [f"P{i + 1}" for i in range(n)]
    x_coords = sorted([int(v) for v in rng.choice(np.arange(10, 10 + n * 10, 5), size=n, replace=False)])
    corr_sign = 1 if rng.random() > 0.45 else -1
    x_span = max(1, x_coords[-1] - x_coords[0])
    target_dy = float(rng.uniform(42.0, 68.0))
    slope = corr_sign * (target_dy / x_span)
    intercept = 18.0 if corr_sign > 0 else 86.0
    noise_scale = 3.5 if complexity == "low" else (6.0 if complexity == "medium" else 8.5)
    y_raw = [
        min(96.0, max(6.0, intercept + slope * (x - x_coords[0]) + float(rng.normal(0, noise_scale))))
        for x in x_coords
    ]
    if complexity == "high":
        y_vals = [float(round(max(5.0, y), 1)) for y in y_raw]
    else:
        y_vals = [float(max(5, int(round(y)))) for y in y_raw]

    # Ensure strictly unique Y values
    seen_y: set[float] = set()
    for i in range(len(y_vals)):
        step = 0.3 if complexity == "high" else 1.0
        while y_vals[i] in seen_y:
            y_vals[i] = round(y_vals[i] + step, 1 if complexity == "high" else 0)
        seen_y.add(y_vals[i])

    pearson_r = float(np.corrcoef(x_coords, y_vals)[0, 1]) if len(x_coords) > 1 else 0.0
    corr_label = "positive" if pearson_r >= 0 else "negative"
    df = pd.DataFrame(
        {
            "Point": point_labels,
            domain["x_label"]: x_coords,
            domain["y_label"]: y_vals,
        }
    )
    metadata["x_coords"] = x_coords
    metadata["point_labels"] = point_labels
    metadata["pearson_r"] = round(pearson_r, 3)
    metadata["correlation"] = corr_label
    return DatasetRecord(
        chart_id=chart_id,
        batch_id=batch_id,
        chart_type="scatter",
        complexity=complexity,
        seed=seed,
        title=domain["title"],
        x_label=domain["x_label"],
        y_label=domain["y_label"],
        unit=domain["unit"],
        x_values=point_labels,
        series=[SeriesData(name=domain["y_label"], values=y_vals)],
        records=df.to_dict(orient="records"),
        metadata=metadata,
        created_at=now_iso,
    )
