"""Real multimodal AI evaluation pipeline supporting Google Gemini and Groq Vision."""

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

ProviderName = Literal["gemini", "groq"]

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class MissingApiKeyError(RuntimeError):
    """Raised when the required provider API key is not configured."""


class GroqApiError(RuntimeError):
    """Structured error raised on non-2xx Groq API responses."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retry_after_s: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after_s = retry_after_s


class GroqClient:
    """Thread-safe lightweight REST client for Groq Vision & model discovery."""

    def __init__(
        self,
        api_key: str,
        base_url: str = GROQ_BASE_URL,
        timeout: float = 45.0,
    ) -> None:
        self._http = httpx.Client(
            base_url=base_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=timeout,
        )

    def _raise_for_response(self, resp: httpx.Response) -> None:
        err_msg = resp.text[:500]
        try:
            payload = resp.json()
            if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
                err_msg = str(payload["error"].get("message") or err_msg)
        except Exception:
            pass

        retry_after_s: float | None = None
        for hdr in ("retry-after", "x-ratelimit-reset-tokens", "x-ratelimit-reset-requests"):
            raw_val = resp.headers.get(hdr)
            parsed = _parse_duration_seconds(raw_val or "")
            if parsed is not None and parsed > 0:
                retry_after_s = max(retry_after_s or 0.0, parsed)

        raise GroqApiError(
            f"Groq HTTP {resp.status_code}: {err_msg}",
            status_code=resp.status_code,
            retry_after_s=retry_after_s,
        )

    def list_models(self) -> list[dict[str, Any]]:
        resp = self._http.get("/models")
        if resp.status_code >= 400:
            self._raise_for_response(resp)
        data = resp.json()
        return list(data.get("data", []) if isinstance(data, dict) else [])

    def create_chat_completion(self, **payload: Any) -> dict[str, Any]:
        resp = self._http.post("/chat/completions", json=payload)
        if resp.status_code >= 400:
            self._raise_for_response(resp)
        data = resp.json()
        return data if isinstance(data, dict) else {}


_EVALUATION_PROMPT_TEMPLATE = """You are being evaluated on visual chart understanding.
Inspect the provided chart image carefully and answer the question using ONLY the visual information in the chart.

Question: {question_text}

Respond using this exact 2-line format:
ANSWER: <concise final value, label, or phrase only>
REASONING: <1 concise sentence explaining what you observed in the chart>"""

_RETRY_DUR_RE = re.compile(
    r"(?:retry\s*(?:in|delay['\":\s]+)|try\s+again\s+in)\s*"
    r"(?:(\d+(?:\.\d+)?)m)?\s*(\d+(?:\.\d+)?)\s*(ms|s)\b",
    re.IGNORECASE,
)
_HEADER_DUR_RE = re.compile(r"^(?:(\d+)m)?(\d+(?:\.\d+)?)(ms|s)?$", re.IGNORECASE)
_THINK_TAG_RE = re.compile(r"<think>.*?</think>\s*", re.DOTALL | re.IGNORECASE)


def infer_provider(model_name: str, provider_hint: str = "auto") -> ProviderName:
    """Resolve provider ('gemini' or 'groq') from explicit hint or model prefix."""
    hint = (provider_hint or "auto").strip().lower()
    if hint in ("gemini", "groq"):
        return hint  # type: ignore[return-value]
    lower = (model_name or "").strip().lower()
    if "groq" in lower or lower.startswith(("qwen/", "meta-llama/llama-4", "meta-models/muse")):
        return "groq"
    return "gemini"


def resolve_api_key(
    explicit_api_key: str | None = None,
    provider: ProviderName = "gemini",
) -> str:
    """Resolve provider API key from explicit runtime override or environment variable."""
    env_name = "GROQ_API_KEY" if provider == "groq" else "GEMINI_API_KEY"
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


def create_groq_client(api_key: str) -> GroqClient:
    """Create a Groq Vision HTTP client (thread-safe, evaluator manages retries)."""
    with _CLIENT_INIT_LOCK:
        return GroqClient(api_key=api_key)


def create_provider_client(provider: ProviderName, api_key: str) -> Any:
    if provider == "groq":
        return create_groq_client(api_key)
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


def list_available_groq_models(api_key: str) -> list[dict[str, str]]:
    """Query Groq API for active multimodal vision-capable models."""
    client = create_groq_client(api_key)
    discovered: list[dict[str, str]] = []
    seen: set[str] = set()
    for model in client.list_models():
        mid = str(model.get("id") or "").strip()
        if not mid or mid in seen or model.get("active") is False:
            continue
        lower = mid.lower()
        # Exclude audio STT, TTS, prompt-guard, and confirmed text-only model families
        if any(
            skip in lower
            for skip in ("whisper", "orpheus", "prompt-guard", "allam", "gpt-oss", "safeguard")
        ):
            continue
        if not (
            lower.startswith(("qwen/", "meta-llama/llama-4", "meta-models/muse"))
            or "vision" in lower
            or "-vl" in lower
        ):
            continue
        seen.add(mid)
        discovered.append(
            {
                "id": mid,
                "label": f"{mid} (Groq)",
                "description": "Live vision model discovered via Groq API",
                "provider": "groq",
            }
        )
    discovered.sort(key=lambda m: m["id"])
    return discovered


def _parse_duration_seconds(raw: str) -> float | None:
    text = (raw or "").strip()
    if not text:
        return None
    match = _HEADER_DUR_RE.match(text)
    if not match:
        return None
    mins = float(match.group(1) or 0.0)
    val = float(match.group(2))
    unit = (match.group(3) or "s").lower()
    if unit == "ms":
        return mins * 60.0 + (val / 1000.0)
    return mins * 60.0 + val


def _extract_retry_delay_seconds(
    error_text: str,
    fallback_s: float,
    header_retry_s: float | None = None,
) -> float:
    """Parse suggested retry wait from 429 error text or HTTP retry headers."""
    parsed_candidates: list[float] = []
    if header_retry_s is not None and header_retry_s > 0:
        parsed_candidates.append(header_retry_s)
    match = _RETRY_DUR_RE.search(error_text or "")
    if match:
        try:
            mins = float(match.group(1) or 0.0)
            val = float(match.group(2))
            unit = (match.group(3) or "s").lower()
            sec = mins * 60.0 + (val / 1000.0 if unit == "ms" else val)
            parsed_candidates.append(sec)
        except ValueError:
            pass
    if parsed_candidates:
        best = max(parsed_candidates)
        return min(75.0, max(1.0, best + 2.0))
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


def _invoke_groq(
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
                    "image_url": {"url": f"data:image/png;base64,{b64}"},
                },
            ],
        }
    ]
    payload: dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "max_completion_tokens": 512,
    }
    if "qwen" in model_name.lower():
        # Keep Qwen3.8 in concise instruct mode to conserve free-tier 8K TPM budget
        payload["reasoning_effort"] = "none"

    response = client.create_chat_completion(**payload)
    choices = response.get("choices") or []
    if not choices:
        return ""
    msg = choices[0].get("message") or {}
    content = msg.get("content")
    if isinstance(content, str):
        cleaned = _THINK_TAG_RE.sub("", content).strip()
        return cleaned
    if isinstance(content, list):
        parts = [str(p.get("text", "")) for p in content if isinstance(p, dict)]
        return _THINK_TAG_RE.sub("", "\n".join(parts)).strip()
    return ""


def evaluate_single_question(
    client: Any,
    model_name: str,
    bundle_item: QuestionBundleItem,
    dataset: DatasetRecord,
    charts_dir: Path = CHARTS_DIR,
    temperature: float = 0.0,
    max_retries: int = 4,
    retry_delay_s: float = 10.0,
    provider: ProviderName | None = None,
) -> QuestionEvaluationResult:
    """Send chart image + question to Gemini or Groq Vision and score against ground truth."""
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
                if active_provider == "groq":
                    raw_text = _invoke_groq(client, model_name, img_path, prompt, temperature)
                else:
                    raw_text = _invoke_gemini(client, model_name, img_path, prompt, temperature)
                break
            except Exception as exc:
                msg = str(exc).upper()
                has_retry_hint = any(
                    tok in msg
                    for tok in (
                        "RETRY IN",
                        "TRY AGAIN IN",
                        "REQUESTSPERMINUTE",
                        "TOKENS PER MINUTE",
                        "PER MINUTE",
                    )
                )
                is_billing_exhausted = (not has_retry_hint) and any(
                    term in msg for term in ("NO CREDITS REMAINING", "INSUFFICIENT_QUOTA")
                )
                is_auth_error = any(
                    term in msg
                    for term in ("INVALID_API_KEY", "INVALID API KEY", "GROQ HTTP 401")
                )
                is_transient = (not is_billing_exhausted and not is_auth_error) and any(
                    tok in msg
                    for tok in ("429", "RESOURCE_EXHAUSTED", "RATE_LIMIT", "RATE LIMIT", "503", "502")
                )
                if is_transient and attempt < max_retries:
                    fallback = retry_delay_s * (attempt + 1)
                    hdr_wait = getattr(exc, "retry_after_s", None)
                    wait_s = _extract_retry_delay_seconds(str(exc), fallback, header_retry_s=hdr_wait)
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
