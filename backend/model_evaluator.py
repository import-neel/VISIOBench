"""Real multimodal AI evaluation pipeline supporting Google Gemini and OpenAI ChatGPT."""

from __future__ import annotations

import base64
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Literal
from PIL import Image

import httpx  # Pre-load httpx safely to avoid concurrent lazy-import races across threads

from backend.answer_checker import check_answer
from backend.config import CHARTS_DIR, DEFAULT_MODEL
from backend.models import DatasetRecord, QuestionBundleItem, QuestionEvaluationResult

ProviderName = Literal["gemini", "openai"]


class MissingApiKeyError(RuntimeError):
    """Raised when the required provider API key is not configured."""


_EVALUATION_PROMPT_TEMPLATE = """You are being evaluated on visual chart understanding.
Inspect the provided chart image carefully and answer the question using ONLY the visual information in the chart.

Question: {question_text}

Respond using this exact 2-line format:
ANSWER: <concise final value, label, or phrase only>
REASONING: <1 concise sentence explaining what you observed in the chart>"""

_RETRY_IN_RE = re.compile(r"retry\s*(?:in|delay['\":\s]+)\s*(\d+(?:\.\d+)?)\s*s", re.IGNORECASE)


def infer_provider(model_name: str, provider_hint: str = "auto") -> ProviderName:
    """Resolve provider ('gemini' or 'openai') from explicit hint or model prefix."""
    hint = (provider_hint or "auto").strip().lower()
    if hint in ("gemini", "openai"):
        return hint  # type: ignore[return-value]
    lower = (model_name or "").strip().lower()
    if lower.startswith(("gpt-", "o1", "o3", "o4", "chatgpt")):
        return "openai"
    return "gemini"


def resolve_api_key(
    explicit_api_key: str | None = None,
    provider: ProviderName = "gemini",
) -> str:
    """Resolve provider API key from explicit runtime override or environment variable."""
    env_name = "OPENAI_API_KEY" if provider == "openai" else "GEMINI_API_KEY"
    key = (explicit_api_key or "").strip() or os.getenv(env_name, "").strip()
    if not key:
        raise MissingApiKeyError(
            f"{env_name} is not configured. Set {env_name} in your environment or .env file, "
            f"or provide a temporary session key in the Model Evaluation settings."
        )
    return key


_CLIENT_INIT_LOCK = threading.Lock()


def create_genai_client(api_key: str) -> Any:
    """Create a Google Gen AI SDK client (thread-safe import)."""
    with _CLIENT_INIT_LOCK:
        from google import genai
        return genai.Client(api_key=api_key)


def create_openai_client(api_key: str) -> Any:
    """Create an OpenAI Python SDK client (thread-safe import, evaluator manages retries)."""
    with _CLIENT_INIT_LOCK:
        from openai import OpenAI
        return OpenAI(api_key=api_key, max_retries=0)


def create_provider_client(provider: ProviderName, api_key: str) -> Any:
    if provider == "openai":
        return create_openai_client(api_key)
    return create_genai_client(api_key)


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
                "description": "Live Gemini model discovered via Google Gen AI SDK",
                "provider": "gemini",
            }
        )
    return discovered


def list_available_openai_models(api_key: str) -> list[dict[str, str]]:
    """Query OpenAI SDK for ChatGPT vision-capable models."""
    client = create_openai_client(api_key)
    discovered: list[dict[str, str]] = []
    seen: set[str] = set()
    for model in client.models.list():
        mid = getattr(model, "id", "") or ""
        lower = mid.lower()
        if not lower.startswith(("gpt-4o", "gpt-4.1", "gpt-5", "chatgpt-4o", "o3", "o4")):
            continue
        if any(
            skip in lower
            for skip in ("audio", "realtime", "transcribe", "tts", "search", "image", "instruct")
        ):
            continue
        if mid in seen:
            continue
        seen.add(mid)
        discovered.append(
            {
                "id": mid,
                "label": f"ChatGPT {mid}",
                "description": "Live OpenAI model discovered via OpenAI SDK",
                "provider": "openai",
            }
        )
    discovered.sort(key=lambda m: m["id"])
    return discovered


def _extract_retry_delay_seconds(error_text: str, fallback_s: float) -> float:
    """Parse suggested retry wait from 429 error text when available."""
    match = _RETRY_IN_RE.search(error_text or "")
    if match:
        try:
            parsed = float(match.group(1))
            return min(75.0, max(1.0, parsed + 2.0))
        except ValueError:
            pass
    return fallback_s


def _invoke_gemini(
    client: Any,
    model_name: str,
    img_path: Path,
    prompt: str,
    temperature: float,
) -> str:
    from google.genai import types

    with Image.open(img_path) as img:
        img_copy = img.copy()

    config = types.GenerateContentConfig(
        temperature=temperature,
        max_output_tokens=1024,
    )
    response = client.models.generate_content(
        model=model_name,
        contents=[img_copy, prompt],
        config=config,
    )
    return (getattr(response, "text", None) or "").strip()


def _invoke_openai(
    client: Any,
    model_name: str,
    img_path: Path,
    prompt: str,
    temperature: float,
) -> str:
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{b64}",
                        "detail": "high",
                    },
                },
            ],
        }
    ]
    lower = model_name.lower()
    is_reasoning_style = lower.startswith(("o1", "o3", "o4", "gpt-5"))
    kwargs: dict[str, Any] = {
        "model": model_name,
        "messages": messages,
    }
    if is_reasoning_style:
        kwargs["max_completion_tokens"] = 1024
    else:
        kwargs["max_tokens"] = 1024
        kwargs["temperature"] = temperature

    try:
        response = client.chat.completions.create(**kwargs)
    except Exception as exc:
        # Some OpenAI reasoning models reject explicit temperature; retry once without it
        if "temperature" in str(exc).lower() and "temperature" in kwargs:
            kwargs.pop("temperature", None)
            response = client.chat.completions.create(**kwargs)
        else:
            raise

    choices = getattr(response, "choices", None) or []
    if not choices:
        return ""
    msg = getattr(choices[0], "message", None)
    content = getattr(msg, "content", None)
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [str(p.get("text", "")) for p in content if isinstance(p, dict)]
        return "\n".join(parts).strip()
    return ""


def evaluate_single_question(
    client: Any,
    model_name: str,
    bundle_item: QuestionBundleItem,
    dataset: DatasetRecord,
    charts_dir: Path = CHARTS_DIR,
    temperature: float = 0.0,
    max_retries: int = 3,
    retry_delay_s: float = 10.0,
    provider: ProviderName | None = None,
) -> QuestionEvaluationResult:
    """Send chart image + question to Gemini or OpenAI ChatGPT and score against ground truth."""
    q = bundle_item.question
    gt = bundle_item.ground_truth
    img_path = charts_dir / (dataset.image_filename or f"{dataset.chart_id}.png")
    active_provider = provider or infer_provider(model_name)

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
        raw_text = ""
        for attempt in range(max_retries + 1):
            try:
                t0 = time.perf_counter()
                if active_provider == "openai":
                    raw_text = _invoke_openai(client, model_name, img_path, prompt, temperature)
                else:
                    raw_text = _invoke_gemini(client, model_name, img_path, prompt, temperature)
                break
            except Exception as exc:
                msg = str(exc).upper()
                has_retry_hint = "RETRY IN" in msg or "REQUESTSPERMINUTE" in msg or "PER MINUTE" in msg
                is_billing_exhausted = not has_retry_hint and any(
                    term in msg
                    for term in ("NO CREDITS REMAINING", "INSUFFICIENT_QUOTA")
                )
                is_transient = (
                    not is_billing_exhausted
                    and (
                        "429" in msg
                        or "RESOURCE_EXHAUSTED" in msg
                        or "RATE_LIMIT" in msg
                        or "503" in msg
                    )
                )
                if is_transient and attempt < max_retries:
                    fallback = retry_delay_s * (attempt + 1)
                    wait_s = _extract_retry_delay_seconds(str(exc), fallback)
                    time.sleep(wait_s)
                    continue
                raise

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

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
    provider: ProviderName | None = None,
) -> list[QuestionEvaluationResult]:
    """Run multimodal evaluation over a list of questions sequentially with progress hooks."""
    active_provider = provider or infer_provider(model_name)
    active_client = client
    if active_client is None:
        resolved_key = resolve_api_key(api_key, provider=active_provider)
        active_client = create_provider_client(active_provider, resolved_key)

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
            provider=active_provider,
        )
        results.append(res)
        if on_progress is not None:
            on_progress(idx, total, res)
        if idx < total and request_delay_ms > 0:
            time.sleep(request_delay_ms / 1000.0)
    return results
