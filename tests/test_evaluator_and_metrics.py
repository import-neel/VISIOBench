"""Tests for model evaluator (API key & failure handling), metrics, and exports."""

from __future__ import annotations

from types import SimpleNamespace
import pytest

from backend.metrics import compute_metrics
from backend.model_evaluator import (
    GroqApiError,
    MissingApiKeyError,
    _extract_retry_delay_seconds,
    evaluate_batch,
    evaluate_single_question,
    infer_provider,
    resolve_api_key,
)
from backend.models import BenchmarkRun, QuestionEvaluationResult
from backend.pipeline import generate_benchmark_batch
from backend.storage import export_batch_zip, export_run_csv, export_run_markdown_report


class _FakeModels:
    def __init__(self, behavior: str):
        self.behavior = behavior
        self.calls = 0

    def generate_content(self, model: str, contents, config):
        self.calls += 1
        if self.behavior == "raise":
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        if self.behavior == "empty":
            return SimpleNamespace(text="   ")
        return SimpleNamespace(text=self.behavior)


class _FakeClient:
    def __init__(self, behavior: str):
        self.models = _FakeModels(behavior)


def test_missing_api_key_handling(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(MissingApiKeyError):
        resolve_api_key(None, provider="gemini")
    with pytest.raises(MissingApiKeyError):
        resolve_api_key(None, provider="groq")
    assert resolve_api_key("test_key_123", provider="gemini") == "test_key_123"
    assert resolve_api_key("gsk_test_123", provider="groq") == "gsk_test_123"
    assert infer_provider("qwen/qwen3.8-27b") == "groq"
    assert infer_provider("gemini-3.5-flash-lite") == "gemini"


def test_groq_vision_evaluator_mocked(tmp_path):
    batch = generate_benchmark_batch(
        num_charts=1,
        chart_types=["bar"],
        complexity="low",
        seed=42,
        questions_per_chart=2,
        charts_dir=tmp_path / "charts",
        datasets_dir=tmp_path / "datasets",
        questions_dir=tmp_path / "questions",
        persist=False,
    )
    ds = batch.datasets[0]
    q0 = batch.questions[0]
    gt0_ans = q0.ground_truth.canonical_display

    class _FakeGroqClient:
        @staticmethod
        def create_chat_completion(**kwargs):
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                "<think>Checking highest bar.</think>\n"
                                f"ANSWER: {gt0_ans}\nREASONING: Verified bar value."
                            )
                        }
                    }
                ]
            }

    res = evaluate_single_question(
        client=_FakeGroqClient(),
        model_name="qwen/qwen3.8-27b",
        bundle_item=q0,
        dataset=ds,
        charts_dir=tmp_path / "charts",
        provider="groq",
    )
    assert res.status == "correct"
    assert res.is_correct is True
    assert res.parsed_model_answer == gt0_ans
    assert "<think>" not in res.raw_model_response


def test_evaluator_handles_success_empty_and_api_errors(tmp_path):
    batch = generate_benchmark_batch(
        num_charts=1,
        chart_types=["bar"],
        complexity="low",
        seed=42,
        questions_per_chart=3,
        charts_dir=tmp_path / "charts",
        datasets_dir=tmp_path / "datasets",
        questions_dir=tmp_path / "questions",
        persist=False,
    )
    ds = batch.datasets[0]
    q0 = batch.questions[0]
    gt0_ans = q0.ground_truth.canonical_display

    ok_res = evaluate_single_question(
        client=_FakeClient(f"ANSWER: {gt0_ans}\nREASONING: Seen directly."),
        model_name="gemini-3.5-flash-lite",
        bundle_item=q0,
        dataset=ds,
        charts_dir=tmp_path / "charts",
    )
    assert ok_res.status == "correct"
    assert ok_res.is_correct is True
    assert ok_res.latency_ms is not None

    err_res = evaluate_single_question(
        client=_FakeClient("raise"),
        model_name="gemini-3.5-flash-lite",
        bundle_item=q0,
        dataset=ds,
        charts_dir=tmp_path / "charts",
        max_retries=0,
    )
    assert err_res.status == "api_error"
    assert err_res.is_correct is None
    assert "RESOURCE_EXHAUSTED" in (err_res.error_message or "")

    empty_res = evaluate_single_question(
        client=_FakeClient("empty"),
        model_name="gemini-3.5-flash-lite",
        bundle_item=q0,
        dataset=ds,
        charts_dir=tmp_path / "charts",
    )
    assert empty_res.status == "missing_response"
    assert empty_res.is_correct is None

    # Transient 429 succeeds automatically on retry
    class _FlakyModels:
        def __init__(self):
            self.calls = 0

        def generate_content(self, model, contents, config):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return SimpleNamespace(text=f"ANSWER: {gt0_ans}\nREASONING: Recovered.")

    flaky_client = SimpleNamespace(models=_FlakyModels())
    retried = evaluate_single_question(
        client=flaky_client,
        model_name="gemini-3.5-flash-lite",
        bundle_item=q0,
        dataset=ds,
        charts_dir=tmp_path / "charts",
        max_retries=1,
        retry_delay_s=0.01,
    )
    assert retried.status == "correct"
    assert flaky_client.models.calls == 2
    assert _extract_retry_delay_seconds("Please retry in 18.5s.", 10.0) == 19.0

    # Gemini Free Tier RPM 429 (even containing "billing details") MUST still retry
    class _GeminiRpmModels:
        def __init__(self):
            self.calls = 0

        def generate_content(self, model, contents, config):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError(
                    "429 RESOURCE_EXHAUSTED. You exceeded your current quota, please check your plan and billing details. "
                    "GenerateRequestsPerMinute limit exceeded on Free Tier. Please retry in 0.01s."
                )
            return SimpleNamespace(text=f"ANSWER: {gt0_ans}\nREASONING: Passed after RPM reset.")

    rpm_client = SimpleNamespace(models=_GeminiRpmModels())
    rpm_res = evaluate_single_question(
        client=rpm_client,
        model_name="gemini-3.5-flash-lite",
        bundle_item=q0,
        dataset=ds,
        charts_dir=tmp_path / "charts",
        max_retries=2,
        retry_delay_s=0.01,
    )
    assert rpm_res.status == "correct"
    assert rpm_client.models.calls == 2

    # Groq TPM 429 rate-limit retries cleanly with retry_after_s header
    class _GroqRateLimitClient:
        def __init__(self):
            self.calls = 0

        def create_chat_completion(self, **kwargs):
            self.calls += 1
            if self.calls == 1:
                raise GroqApiError(
                    "Groq HTTP 429: Rate limit reached for model `qwen/qwen3.8-27b` on tokens per minute. Please try again in 10ms.",
                    status_code=429,
                    retry_after_s=0.01,
                )
            return {
                "choices": [
                    {"message": {"content": f"ANSWER: {gt0_ans}\nREASONING: Recovered on retry."}}
                ]
            }

    groq_rl_client = _GroqRateLimitClient()
    groq_rl_res = evaluate_single_question(
        client=groq_rl_client,
        model_name="qwen/qwen3.8-27b",
        bundle_item=q0,
        dataset=ds,
        charts_dir=tmp_path / "charts",
        provider="groq",
        max_retries=2,
        retry_delay_s=0.01,
    )
    assert groq_rl_res.status == "correct"
    assert groq_rl_client.calls == 2

    # Invalid API key / 401 auth errors must fail fast without retrying
    class _BadKeyGroqClient:
        def __init__(self):
            self.calls = 0

        def create_chat_completion(self, **kwargs):
            self.calls += 1
            raise GroqApiError("Groq HTTP 401: Invalid API Key", status_code=401)

    bad_key_client = _BadKeyGroqClient()
    fast_fail = evaluate_single_question(
        client=bad_key_client,
        model_name="qwen/qwen3.8-27b",
        bundle_item=q0,
        dataset=ds,
        charts_dir=tmp_path / "charts",
        provider="groq",
        max_retries=3,
        retry_delay_s=5.0,
    )
    assert fast_fail.status == "api_error"
    assert bad_key_client.calls == 1


def test_grouped_chart_batch_and_fallback(tmp_path):
    """Verify multi-question per-chart grouping uses 1 API call per chart with missing-item fallback."""
    import json

    batch = generate_benchmark_batch(
        num_charts=1,
        chart_types=["bar"],
        complexity="low",
        seed=42,
        questions_per_chart=3,
        charts_dir=tmp_path / "charts",
        datasets_dir=tmp_path / "datasets",
        questions_dir=tmp_path / "questions",
        persist=False,
    )
    ds_map = {d.chart_id: d for d in batch.datasets}
    qs = batch.questions[:3]

    class _GroupedGroqClient:
        def __init__(self):
            self.calls = 0

        def create_chat_completion(self, **kwargs):
            self.calls += 1
            if self.calls == 1:
                # Omit question 3 to exercise single-question fallback cleanly
                payload = {
                    "answers": [
                        {"index": 1, "answer": qs[0].ground_truth.canonical_display, "reasoning": "Chart bar max"},
                        {"index": 2, "answer": qs[1].ground_truth.canonical_display, "reasoning": "Direct value"},
                    ]
                }
                return {"choices": [{"message": {"content": json.dumps(payload)}}]}
            return {
                "choices": [
                    {
                        "message": {
                            "content": f"ANSWER: {qs[2].ground_truth.canonical_display}\nREASONING: Fallback answer."
                        }
                    }
                ]
            }

    client = _GroupedGroqClient()
    res = evaluate_batch(
        questions=qs,
        datasets_by_id=ds_map,
        model_name="qwen/qwen3.8-27b",
        client=client,
        charts_dir=tmp_path / "charts",
        provider="groq",
    )
    assert len(res) == 3
    assert all(r.status == "correct" for r in res)
    # 1 grouped call (covers Q1+Q2) + 1 fallback call (for omitted Q3)
    assert client.calls == 2

    # Verify Groq 429 header parser prefers retry-after and ignores daily request reset
    import httpx
    from backend.model_evaluator import GroqClient

    gc = GroqClient("gsk_dummy")
    fake_429 = httpx.Response(
        status_code=429,
        headers={"retry-after": "12", "x-ratelimit-reset-requests": "4m19s"},
        json={"error": {"message": "Rate limit reached on tokens per minute (TPM). Try again in 12s."}},
    )
    with pytest.raises(GroqApiError) as ei:
        gc._raise_for_response(fake_429)
    assert ei.value.retry_after_s == 12.0
    assert ei.value.should_retry is True

    # Daily TPD limit / x-should-retry: false fails fast immediately (1 call, no 75s sleeps)
    class _TpdExhaustedClient:
        def __init__(self):
            self.calls = 0

        def create_chat_completion(self, **kwargs):
            self.calls += 1
            raise GroqApiError(
                "Groq HTTP 429: Rate limit reached on tokens per day (TPD). Please try again in 7m49s.",
                status_code=429,
                retry_after_s=469.0,
                should_retry=False,
            )

    tpd_client = _TpdExhaustedClient()
    tpd_res = evaluate_single_question(
        client=tpd_client,
        model_name="qwen/qwen3.8-27b",
        bundle_item=qs[0],
        dataset=ds_map[qs[0].question.chart_id],
        charts_dir=tmp_path / "charts",
        provider="groq",
        max_retries=5,
        retry_delay_s=5.0,
    )
    assert tpd_res.status == "api_error"
    assert tpd_client.calls == 1


def test_metrics_exclude_api_errors_from_accuracy_and_exports(tmp_path):
    results = [
        QuestionEvaluationResult(
            question_id="q1",
            chart_id="c1",
            chart_type="bar",
            complexity="low",
            category="max_min",
            question_text="Q1?",
            answer_type="label",
            expected_answer="North",
            raw_model_response="ANSWER: North",
            parsed_model_answer="North",
            status="correct",
            is_correct=True,
            latency_ms=200.0,
        ),
        QuestionEvaluationResult(
            question_id="q2",
            chart_id="c1",
            chart_type="bar",
            complexity="low",
            category="value_extraction",
            question_text="Q2?",
            answer_type="number",
            expected_answer="50",
            raw_model_response="ANSWER: 40",
            parsed_model_answer="40",
            status="incorrect",
            is_correct=False,
            latency_ms=400.0,
            failure_type="numerical_reading_error",
            mismatch_reason="Off by 10",
            numeric_error=-10.0,
        ),
        QuestionEvaluationResult(
            question_id="q3",
            chart_id="c1",
            chart_type="bar",
            complexity="low",
            category="aggregation",
            question_text="Q3?",
            answer_type="number",
            expected_answer="100",
            status="api_error",
            is_correct=None,
            latency_ms=50.0,
            error_message="Timeout",
        ),
    ]
    m = compute_metrics(results)
    assert m.total_questions == 3
    assert m.evaluated_valid == 2
    assert m.correct_count == 1
    assert m.incorrect_count == 1
    assert m.api_error_count == 1
    # API error MUST NOT reduce accuracy below 50.0%
    assert m.overall_accuracy == 50.0
    assert m.avg_latency_ms == 300.0
    assert m.min_latency_ms == 200.0
    assert m.max_latency_ms == 400.0
    assert len(m.failure_patterns) == 1
    assert m.failure_patterns[0].pattern == "numerical_reading_error"

    run = BenchmarkRun(
        run_id="run_test_001",
        batch_id="batch_test_001",
        model_name="gemini-3.5-flash-lite",
        status="completed_with_errors",
        created_at="2026-12-06T00:00:00Z",
        completed_at="2026-12-06T00:01:00Z",
        config={"model_name": "gemini-3.5-flash-lite"},
        total_questions=3,
        completed_questions=3,
        results=results,
        metrics=m,
    )
    csv_out = export_run_csv(run)
    assert "run_test_001" in csv_out
    assert "numerical_reading_error" in csv_out
    md_out = export_run_markdown_report(run)
    assert "50.00%" in md_out
    assert "API Errors (Excluded from Accuracy)" in md_out

    batch = generate_benchmark_batch(
        num_charts=2,
        chart_types=["bar", "line"],
        complexity="low",
        seed=10,
        questions_per_chart=2,
        charts_dir=tmp_path / "c",
        datasets_dir=tmp_path / "d",
        questions_dir=tmp_path / "q",
        persist=False,
    )
    zbytes = export_batch_zip(batch, charts_dir=tmp_path / "c")
    assert len(zbytes) > 1000
    assert evaluate_batch(batch.questions[:1], {d.chart_id: d for d in batch.datasets}, client=_FakeClient("ANSWER: 10"), charts_dir=tmp_path / "c", request_delay_ms=0)[0].question_id == batch.questions[0].question.question_id
