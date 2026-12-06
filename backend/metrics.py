"""Evaluation metrics and factual failure-pattern aggregation."""

from __future__ import annotations

from collections import defaultdict
from backend.models import (
    BenchmarkMetrics,
    CategoryMetrics,
    ChartTypeMetrics,
    ComplexityMetrics,
    FailurePatternSummary,
    QuestionEvaluationResult,
)

_FAILURE_DESCRIPTIONS = {
    "numerical_reading_error": "Model extracted an inaccurate numeric value from bar heights, line markers, or data labels.",
    "arithmetic_or_aggregation_error": "Model miscalculated sums, averages, or pairwise differences from extracted chart values.",
    "wrong_category_selection": "Model selected the wrong category, period, or data point for extrema or comparison questions.",
    "trend_misinterpretation": "Model misidentified the overall slope, correlation sign, or largest consecutive step change.",
    "magnitude_or_scale_error": "Model misread chart scale or order of magnitude by a wide margin.",
    "unparseable_or_ambiguous_response": "Model output lacked a clear parseable answer or mentioned conflicting chart items.",
}


def _calc_accuracy(correct: int, evaluated: int) -> float | None:
    if evaluated <= 0:
        return None
    return round((correct / evaluated) * 100.0, 2)


def _calc_avg_latency(latencies: list[float]) -> float | None:
    if not latencies:
        return None
    return round(sum(latencies) / len(latencies), 2)


def compute_metrics(results: list[QuestionEvaluationResult]) -> BenchmarkMetrics:
    """Compute rigorous evaluation metrics separating API failures from reasoning accuracy."""
    total = len(results)
    correct_count = sum(1 for r in results if r.status == "correct")
    incorrect_count = sum(1 for r in results if r.status == "incorrect")
    api_error_count = sum(1 for r in results if r.status == "api_error")
    missing_response_count = sum(1 for r in results if r.status == "missing_response")
    unevaluated_count = sum(1 for r in results if r.status == "unevaluated")

    evaluated_valid = correct_count + incorrect_count
    overall_accuracy = _calc_accuracy(correct_count, evaluated_valid)

    valid_latencies = [
        r.latency_ms
        for r in results
        if r.latency_ms is not None and r.status in ("correct", "incorrect", "missing_response")
    ]
    avg_lat = _calc_avg_latency(valid_latencies)
    min_lat = round(min(valid_latencies), 2) if valid_latencies else None
    max_lat = round(max(valid_latencies), 2) if valid_latencies else None

    # Group by category
    cat_groups: dict[str, list[QuestionEvaluationResult]] = defaultdict(list)
    chart_groups: dict[str, list[QuestionEvaluationResult]] = defaultdict(list)
    comp_groups: dict[str, list[QuestionEvaluationResult]] = defaultdict(list)
    failure_groups: dict[str, list[str]] = defaultdict(list)

    for r in results:
        cat_groups[r.category].append(r)
        chart_groups[r.chart_type].append(r)
        comp_groups[r.complexity].append(r)
        if r.status == "incorrect":
            ftype = r.failure_type or "unparseable_or_ambiguous_response"
            failure_groups[ftype].append(r.question_id)

    by_category: list[CategoryMetrics] = []
    for cat, items in sorted(cat_groups.items()):
        c_ok = sum(1 for x in items if x.status == "correct")
        c_err = sum(1 for x in items if x.status == "incorrect")
        c_api = sum(1 for x in items if x.status == "api_error")
        c_miss = sum(1 for x in items if x.status == "missing_response")
        c_un = sum(1 for x in items if x.status == "unevaluated")
        c_eval = c_ok + c_err
        lats = [x.latency_ms for x in items if x.latency_ms is not None and x.status != "api_error"]
        by_category.append(
            CategoryMetrics(
                category=cat,
                total=len(items),
                evaluated=c_eval,
                correct=c_ok,
                incorrect=c_err,
                api_errors=c_api,
                missing_responses=c_miss,
                unevaluated=c_un,
                accuracy=_calc_accuracy(c_ok, c_eval),
                avg_latency_ms=_calc_avg_latency(lats),
            )
        )

    by_chart_type: list[ChartTypeMetrics] = []
    for ctype, items in sorted(chart_groups.items()):
        c_ok = sum(1 for x in items if x.status == "correct")
        c_err = sum(1 for x in items if x.status == "incorrect")
        c_api = sum(1 for x in items if x.status == "api_error")
        c_miss = sum(1 for x in items if x.status == "missing_response")
        c_un = sum(1 for x in items if x.status == "unevaluated")
        c_eval = c_ok + c_err
        lats = [x.latency_ms for x in items if x.latency_ms is not None and x.status != "api_error"]
        by_chart_type.append(
            ChartTypeMetrics(
                chart_type=ctype,
                total=len(items),
                evaluated=c_eval,
                correct=c_ok,
                incorrect=c_err,
                api_errors=c_api,
                missing_responses=c_miss,
                unevaluated=c_un,
                accuracy=_calc_accuracy(c_ok, c_eval),
                avg_latency_ms=_calc_avg_latency(lats),
            )
        )

    by_complexity: list[ComplexityMetrics] = []
    for comp in ("low", "medium", "high"):
        items = comp_groups.get(comp, [])
        if not items:
            continue
        c_ok = sum(1 for x in items if x.status == "correct")
        c_err = sum(1 for x in items if x.status == "incorrect")
        c_eval = c_ok + c_err
        by_complexity.append(
            ComplexityMetrics(
                complexity=comp,
                total=len(items),
                evaluated=c_eval,
                correct=c_ok,
                incorrect=c_err,
                accuracy=_calc_accuracy(c_ok, c_eval),
            )
        )

    failure_patterns: list[FailurePatternSummary] = []
    for ftype, q_ids in sorted(failure_groups.items(), key=lambda kv: -len(kv[1])):
        failure_patterns.append(
            FailurePatternSummary(
                pattern=ftype,
                count=len(q_ids),
                description=_FAILURE_DESCRIPTIONS.get(
                    ftype,
                    "Observed mismatch between model output and independent ground truth.",
                ),
                example_question_ids=q_ids[:5],
            )
        )

    return BenchmarkMetrics(
        total_questions=total,
        evaluated_valid=evaluated_valid,
        correct_count=correct_count,
        incorrect_count=incorrect_count,
        api_error_count=api_error_count,
        missing_response_count=missing_response_count,
        unevaluated_count=unevaluated_count,
        overall_accuracy=overall_accuracy,
        avg_latency_ms=avg_lat,
        min_latency_ms=min_lat,
        max_latency_ms=max_lat,
        by_category=by_category,
        by_chart_type=by_chart_type,
        by_complexity=by_complexity,
        failure_patterns=failure_patterns,
    )
