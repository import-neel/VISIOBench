"""Real multimodal AI evaluation pipeline using the official Google Gen AI SDK."""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Any, Callable
from PIL import Image

from backend.answer_checker import check_answer
from backend.config import CHARTS_DIR, DEFAULT_MODEL
from backend.models import DatasetRecord, QuestionBundleItem, QuestionEvaluationResult


class MissingApiKeyError(RuntimeError):
    """Raised when GEMINI_API_KEY is not configured."""


_EVALUATION_PROMPT_TEMPLATE = """You are being evaluated on visual chart understanding.
Inspect the provided chart image carefully and answer the question using ONLY the visual information in the chart.

Question: {question_text}

Respond using this exact 2-line format:
ANSWER: <concise final value, label, or phrase only>
REASONING: <1 concise sentence explaining what you observed in the chart>"""


def resolve_api_key(explicit_api_key: str | None = None) -> str:
    """Resolve Gemini API key from explicit runtime override or environment variable."""
    key = (explicit_api_key or "").strip() or os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise MissingApiKeyError(
            "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in your environment or .env file, "
            "or provide a temporary session key in the Model Evaluation settings."
        )
    return key


def create_genai_client(api_key: str) -> Any:
    """Create a Google Gen AI SDK client."""
    from google import genai
    return genai.Client(api_key=api_key)


def list_available_vision_models(api_key: str) -> list[dict[str, str]]:
    """Query Google Gen AI SDK for active multimodal generateContent models."""
    client = create_genai_client(api_key)
    discovered: list[dict[str, str]] = []
    for model in client.models.list():
        raw_name = getattr(model, "name", "") or ""
        model_id = raw_name.removeprefix("models/")
        lower = model_id.lower()
        actions = getattr(model, "supported_actions", None) or []
        if "gemini" not in lower:
            continue
        if actions and "generateContent" not in actions:
            continue
        if any(skip in lower for skip in ("embedding", "-image", "nano-banana", "2.5-flash", "2.5-pro", "2.0-")):
            continue
        discovered.append(
            {
                "id": model_id,
                "label": getattr(model, "display_name", None) or model_id,
                "description": "Live model discovered via Google Gen AI SDK",
            }
        )
    return discovered


_RETRY_IN_RE = re.compile(r"retry\s*(?:in|delay['\":\s]+)\s*(\d+(?:\.\d+)?)\s*s", re.IGNORECASE)


def _extract_retry_delay_seconds(error_text: str, fallback_s: float) -> float:
    """Parse suggested retry wait from Gemini 429 error text when available."""
    match = _RETRY_IN_RE.search(error_text or "")
    if match:
        try:
            parsed = float(match.group(1))
            return min(65.0, max(1.0, parsed + 1.5))
        except ValueError:
            pass
    return fallback_s


def evaluate_single_question(
    client: Any,
    model_name: str,
    bundle_item: QuestionBundleItem,
    dataset: DatasetRecord,
    charts_dir: Path = CHARTS_DIR,
    temperature: float = 0.0,
    max_retries: int = 3,
    retry_delay_s: float = 10.0,
) -> QuestionEvaluationResult:
    """Send chart image + question to Gemini and score against independent ground truth."""
    q = bundle_item.question
    gt = bundle_item.ground_truth
    img_path = charts_dir / (dataset.image_filename or f"{dataset.chart_id}.png")

    if not img_path.exists():
        return QuestionEvaluationResult(
            question_id=q.question_id,
            chart_id=q.chart_id,
            chart_type=q.chart_type,
            complexity=q.complexity,
            category=q.category,
            question_text=q.question_text,
            answer_type=q.answer_type,
            expected_answer=gt.canonical_display,
            unit=gt.unit,
            status="api_error",
            is_correct=None,
            error_message=f"Chart image file not found: {img_path.name}",
            computation_trace=gt.computation_trace,
            image_filename=dataset.image_filename,
        )

    prompt = _EVALUATION_PROMPT_TEMPLATE.format(question_text=q.question_text)
    t0 = time.perf_counter()

    try:
        from google.genai import types

        with Image.open(img_path) as img:
            img_copy = img.copy()

        config = types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=1024,
        )
        response = None
        for attempt in range(max_retries + 1):
            try:
                t0 = time.perf_counter()
                response = client.models.generate_content(
                    model=model_name,
                    contents=[img_copy, prompt],
                    config=config,
                )
                break
            except Exception as exc:
                msg = str(exc).upper()
                is_transient = "429" in msg or "RESOURCE_EXHAUSTED" in msg or "503" in msg
                if is_transient and attempt < max_retries:
                    fallback = retry_delay_s * (attempt + 1)
                    wait_s = _extract_retry_delay_seconds(str(exc), fallback)
                    time.sleep(wait_s)
                    continue
                raise

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        raw_text = (getattr(response, "text", None) or "").strip()

        if not raw_text:
            return QuestionEvaluationResult(
                question_id=q.question_id,
                chart_id=q.chart_id,
                chart_type=q.chart_type,
                complexity=q.complexity,
                category=q.category,
                question_text=q.question_text,
                answer_type=q.answer_type,
                expected_answer=gt.canonical_display,
                unit=gt.unit,
                raw_model_response="",
                parsed_model_answer="",
                status="missing_response",
                is_correct=None,
                latency_ms=latency_ms,
                error_message="Model returned an empty text response.",
                computation_trace=gt.computation_trace,
                image_filename=dataset.image_filename,
            )

        checked = check_answer(raw_text, gt, dataset=dataset)
        return QuestionEvaluationResult(
            question_id=q.question_id,
            chart_id=q.chart_id,
            chart_type=q.chart_type,
            complexity=q.complexity,
            category=q.category,
            question_text=q.question_text,
            answer_type=q.answer_type,
            expected_answer=gt.canonical_display,
            unit=gt.unit,
            raw_model_response=raw_text,
            parsed_model_answer=checked.parsed_answer,
            status="correct" if checked.is_correct else "incorrect",
            is_correct=checked.is_correct,
            latency_ms=latency_ms,
            mismatch_reason=checked.mismatch_reason,
            failure_type=checked.failure_type,
            numeric_error=checked.numeric_error,
            computation_trace=gt.computation_trace,
            image_filename=dataset.image_filename,
        )

    except Exception as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return QuestionEvaluationResult(
            question_id=q.question_id,
            chart_id=q.chart_id,
            chart_type=q.chart_type,
            complexity=q.complexity,
            category=q.category,
            question_text=q.question_text,
            answer_type=q.answer_type,
            expected_answer=gt.canonical_display,
            unit=gt.unit,
            raw_model_response="",
            parsed_model_answer="",
            status="api_error",
            is_correct=None,
            latency_ms=latency_ms,
            error_message=f"{type(exc).__name__}: {str(exc)[:650]}",
            computation_trace=gt.computation_trace,
            image_filename=dataset.image_filename,
        )


def evaluate_batch(
    questions: list[QuestionBundleItem],
    datasets_by_id: dict[str, DatasetRecord],
    model_name: str = DEFAULT_MODEL,
    api_key: str | None = None,
    client: Any | None = None,
    charts_dir: Path = CHARTS_DIR,
    temperature: float = 0.0,
    request_delay_ms: int = 150,
    on_progress: Callable[[int, int, QuestionEvaluationResult], None] | None = None,
) -> list[QuestionEvaluationResult]:
    """Run multimodal evaluation over a list of questions sequentially with progress hooks."""
    active_client = client
    if active_client is None:
        resolved_key = resolve_api_key(api_key)
        active_client = create_genai_client(resolved_key)

    results: list[QuestionEvaluationResult] = []
    total = len(questions)
    for idx, bundle_item in enumerate(questions, start=1):
        ds = datasets_by_id[bundle_item.question.chart_id]
        res = evaluate_single_question(
            client=active_client,
            model_name=model_name,
            bundle_item=bundle_item,
            dataset=ds,
            charts_dir=charts_dir,
            temperature=temperature,
        )
        results.append(res)
        if on_progress is not None:
            on_progress(idx, total, res)
        if idx < total and request_delay_ms > 0:
            time.sleep(request_delay_ms / 1000.0)
    return results
