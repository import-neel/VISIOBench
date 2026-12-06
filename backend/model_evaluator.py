"""Real multimodal AI evaluation pipeline supporting Google Gemini and Groq Vision."""

from __future__ import annotations

import base64
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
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
        should_retry: bool = True,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after_s = retry_after_s
        self.should_retry = should_retry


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

        retry_after_s: float | None = _parse_duration_seconds(resp.headers.get("retry-after") or "")
        if retry_after_s is None or retry_after_s <= 0:
            lower_err = err_msg.lower()
            hdr = (
                "x-ratelimit-reset-requests"
                if ("requests per" in lower_err or "rpm" in lower_err or "rpd" in lower_err)
                else "x-ratelimit-reset-tokens"
            )
            parsed = _parse_duration_seconds(resp.headers.get(hdr) or "")
            if parsed is not None and parsed > 0:
                retry_after_s = parsed

        should_retry_hdr = (resp.headers.get("x-should-retry") or "").strip().lower()
        should_retry = should_retry_hdr != "false"
        if retry_after_s is not None and retry_after_s > 90.0:
            should_retry = False

        raise GroqApiError(
            f"Groq HTTP {resp.status_code}: {err_msg}",
            status_code=resp.status_code,
            retry_after_s=retry_after_s,
            should_retry=should_retry,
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

_GROUPED_PROMPT_TEMPLATE = """You are being evaluated on visual chart understanding.
Inspect the provided chart image carefully using ONLY the visual information in the chart and answer ALL numbered questions below.

{questions_block}

Respond using valid JSON ONLY matching this exact schema:
{{"answers": [{{"index": 1, "answer": "<concise final value, label, or phrase only>", "reasoning": "<1 concise visual observation sentence>"}}]}}"""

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
        return min(75.0, max(1.0, best + 0.5))
    return fallback_s


def _is_fatal_provider_error(exc: Exception) -> tuple[bool, bool, bool]:
    """Return (is_quota_or_billing_exhausted, is_auth_error, is_transient)."""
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
    is_daily_cap = (
        any(tok in msg for tok in ("TOKENS PER DAY", "(TPD)", "REQUESTS PER DAY", "(RPD)"))
        or (getattr(exc, "retry_after_s", None) or 0.0) > 90.0
        or (getattr(exc, "should_retry", True) is False)
    )
    if not is_daily_cap:
        match = _RETRY_DUR_RE.search(msg)
        if match:
            try:
                mins = float(match.group(1) or 0.0)
                val = float(match.group(2))
                sec = mins * 60.0 + (val / 1000.0 if match.group(3).lower() == "ms" else val)
                if sec > 90.0:
                    is_daily_cap = True
            except ValueError:
                pass
    is_billing_exhausted = is_daily_cap or (
        (not has_retry_hint)
        and any(term in msg for term in ("NO CREDITS REMAINING", "INSUFFICIENT_QUOTA"))
    )
    is_auth_error = any(
        term in msg for term in ("INVALID_API_KEY", "INVALID API KEY", "GROQ HTTP 401")
    )
    is_transient = (not is_billing_exhausted and not is_auth_error) and any(
        tok in msg
        for tok in ("429", "RESOURCE_EXHAUSTED", "RATE_LIMIT", "RATE LIMIT", "503", "502")
    )
    return is_billing_exhausted, is_auth_error, is_transient


def _invoke_gemini(
    client: Any,
    model_name: str,
    img_path: Path,
    prompt: str,
    temperature: float,
    *,
    json_mode: bool = False,
    max_tokens: int = 1024,
) -> str:
    from google.genai import types

    with Image.open(img_path) as img:
        img_copy = img.copy()

    cfg_kwargs: dict[str, Any] = {
        "temperature": temperature,
        "max_output_tokens": max_tokens,
    }
    if json_mode:
        cfg_kwargs["response_mime_type"] = "application/json"

    config = types.GenerateContentConfig(**cfg_kwargs)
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
    *,
    json_mode: bool = False,
    max_tokens: int = 512,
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
        "max_completion_tokens": max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    if "qwen" in model_name.lower():
        # Keep Qwen3.8 in concise instruct mode to conserve free-tier ITPM/TPM budget
        payload["reasoning_effort"] = "none"

    response = client.create_chat_completion(**payload)
    choices = response.get("choices") or []
    if not choices:
        return ""
    msg = choices[0].get("message") or {}
    content = msg.get("content")
    if isinstance(content, str):
        return _THINK_TAG_RE.sub("", content).strip()
    if isinstance(content, list):
        parts = [str(p.get("text", "")) for p in content if isinstance(p, dict)]
        return _THINK_TAG_RE.sub("", "\n".join(parts)).strip()
    return ""


def _call_with_retries(
    invoke_fn: Callable[[], str],
    *,
    max_retries: int,
    retry_delay_s: float,
) -> tuple[str, float]:
    """Execute invoke_fn with 429/503 retries; returns (raw_text, last_call_latency_ms)."""
    t0 = time.perf_counter()
    for attempt in range(max_retries + 1):
        try:
            t0 = time.perf_counter()
            raw_text = invoke_fn()
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return raw_text, latency_ms
        except Exception as exc:
            _, _, is_transient = _is_fatal_provider_error(exc)
            if is_transient and attempt < max_retries:
                fallback = retry_delay_s * (attempt + 1)
                hdr_wait = getattr(exc, "retry_after_s", None)
                wait_s = _extract_retry_delay_seconds(str(exc), fallback, header_retry_s=hdr_wait)
                time.sleep(wait_s)
                continue
            raise
    return "", round((time.perf_counter() - t0) * 1000.0, 2)


def _score_question_response(
    bundle_item: QuestionBundleItem,
    dataset: DatasetRecord,
    raw_text: str,
    latency_ms: float,
) -> QuestionEvaluationResult:
    q = bundle_item.question
    gt = bundle_item.ground_truth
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


def _make_api_error_result(
    bundle_item: QuestionBundleItem,
    dataset: DatasetRecord,
    error_message: str,
    latency_ms: float | None = None,
) -> QuestionEvaluationResult:
    q = bundle_item.question
    gt = bundle_item.ground_truth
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
        error_message=error_message,
        computation_trace=gt.computation_trace,
        image_filename=dataset.image_filename,
    )


def evaluate_single_question(
    client: Any,
    model_name: str,
    bundle_item: QuestionBundleItem,
    dataset: DatasetRecord,
    charts_dir: Path = CHARTS_DIR,
    temperature: float = 0.0,
    max_retries: int = 6,
    retry_delay_s: float = 10.0,
    provider: ProviderName | None = None,
) -> QuestionEvaluationResult:
    """Send chart image + question to Gemini or Groq Vision and score against ground truth."""
    img_path = charts_dir / (dataset.image_filename or f"{dataset.chart_id}.png")
    active_provider = provider or infer_provider(model_name)

    if not img_path.exists():
        return _make_api_error_result(
            bundle_item, dataset, f"Chart image file not found: {img_path.name}"
        )

    prompt = _EVALUATION_PROMPT_TEMPLATE.format(question_text=bundle_item.question.question_text)
    t_start = time.perf_counter()

    try:
        raw_text, latency_ms = _call_with_retries(
            lambda: (
                _invoke_groq(client, model_name, img_path, prompt, temperature)
                if active_provider == "groq"
                else _invoke_gemini(client, model_name, img_path, prompt, temperature)
            ),
            max_retries=max_retries,
            retry_delay_s=retry_delay_s,
        )
        return _score_question_response(bundle_item, dataset, raw_text, latency_ms)
    except Exception as exc:
        latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return _make_api_error_result(
            bundle_item,
            dataset,
            f"{type(exc).__name__}: {str(exc)[:650]}",
            latency_ms=latency_ms,
        )


def _extract_json_answers(raw_text: str) -> dict[int, tuple[str, str]]:
    """Parse grouped JSON payload into {1-based-index: (answer, reasoning)}."""
    cleaned = _THINK_TAG_RE.sub("", raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
    data = json.loads(cleaned)
    items = data.get("answers") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ValueError("Missing answers list in grouped JSON output")
    out: dict[int, tuple[str, str]] = {}
    for pos, entry in enumerate(items, start=1):
        if not isinstance(entry, dict):
            continue
        raw_idx = entry.get("index", pos)
        try:
            idx = int(str(raw_idx).strip().lstrip("Qq#"))
        except ValueError:
            continue
        ans = str(entry.get("answer") or "").strip()
        rsn = str(entry.get("reasoning") or "").strip()
        out[idx] = (ans, rsn)
    return out


def evaluate_chart_group(
    client: Any,
    model_name: str,
    group_items: list[QuestionBundleItem],
    dataset: DatasetRecord,
    charts_dir: Path = CHARTS_DIR,
    temperature: float = 0.0,
    max_retries: int = 6,
    retry_delay_s: float = 10.0,
    provider: ProviderName | None = None,
) -> list[QuestionEvaluationResult]:
    """Evaluate all questions for one chart image in a single multimodal call."""
    if not group_items:
        return []
    if len(group_items) == 1:
        return [
            evaluate_single_question(
                client=client,
                model_name=model_name,
                bundle_item=group_items[0],
                dataset=dataset,
                charts_dir=charts_dir,
                temperature=temperature,
                max_retries=max_retries,
                retry_delay_s=retry_delay_s,
                provider=provider,
            )
        ]

    img_path = charts_dir / (dataset.image_filename or f"{dataset.chart_id}.png")
    active_provider = provider or infer_provider(model_name)
    if not img_path.exists():
        return [
            _make_api_error_result(item, dataset, f"Chart image file not found: {img_path.name}")
            for item in group_items
        ]

    q_block = "\n".join(
        f"{idx}. [{item.question.category}] {item.question.question_text}"
        for idx, item in enumerate(group_items, start=1)
    )
    prompt = _GROUPED_PROMPT_TEMPLATE.format(questions_block=q_block)
    t_start = time.perf_counter()

    try:
        raw_text, call_latency_ms = _call_with_retries(
            lambda: (
                _invoke_groq(
                    client,
                    model_name,
                    img_path,
                    prompt,
                    temperature,
                    json_mode=True,
                    max_tokens=480,
                )
                if active_provider == "groq"
                else _invoke_gemini(
                    client,
                    model_name,
                    img_path,
                    prompt,
                    temperature,
                    json_mode=True,
                    max_tokens=768,
                )
            ),
            max_retries=max_retries,
            retry_delay_s=retry_delay_s,
        )
    except Exception as exc:
        latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        err_msg = f"{type(exc).__name__}: {str(exc)[:650]}"
        return [
            _make_api_error_result(item, dataset, err_msg, latency_ms=latency_ms)
            for item in group_items
        ]

    try:
        parsed_by_idx = _extract_json_answers(raw_text)
    except Exception:
        # Mocked or non-JSON model output falls back seamlessly to per-question calls
        return [
            evaluate_single_question(
                client=client,
                model_name=model_name,
                bundle_item=item,
                dataset=dataset,
                charts_dir=charts_dir,
                temperature=temperature,
                max_retries=max_retries,
                retry_delay_s=retry_delay_s,
                provider=active_provider,
            )
            for item in group_items
        ]

    per_q_latency = round(call_latency_ms / len(group_items), 2)
    results: list[QuestionEvaluationResult] = []
    for idx, item in enumerate(group_items, start=1):
        pair = parsed_by_idx.get(idx)
        if pair is None or not pair[0]:
            results.append(
                evaluate_single_question(
                    client=client,
                    model_name=model_name,
                    bundle_item=item,
                    dataset=dataset,
                    charts_dir=charts_dir,
                    temperature=temperature,
                    max_retries=max_retries,
                    retry_delay_s=retry_delay_s,
                    provider=active_provider,
                )
            )
            continue
        ans_text, rsn_text = pair
        formatted = f"ANSWER: {ans_text}\nREASONING: {rsn_text}".strip()
        results.append(_score_question_response(item, dataset, formatted, per_q_latency))

    return results


def group_questions_by_chart(
    questions: list[QuestionBundleItem],
    datasets_by_id: dict[str, DatasetRecord],
) -> list[tuple[DatasetRecord, list[QuestionBundleItem]]]:
    """Group questions by chart_id while preserving chart appearance order."""
    grouped: dict[str, list[QuestionBundleItem]] = {}
    for item in questions:
        grouped.setdefault(item.question.chart_id, []).append(item)
    return [(datasets_by_id[cid], items) for cid, items in grouped.items()]


def evaluate_batch(
    questions: list[QuestionBundleItem],
    datasets_by_id: dict[str, DatasetRecord],
    model_name: str = DEFAULT_MODEL,
    api_key: str | None = None,
    client: Any | None = None,
    charts_dir: Path = CHARTS_DIR,
    temperature: float = 0.0,
    request_delay_ms: int = 0,
    on_progress: Callable[[int, int, QuestionEvaluationResult], None] | None = None,
    provider: ProviderName | None = None,
) -> list[QuestionEvaluationResult]:
    """Run chart-grouped multimodal evaluation with parallel Gemini and ordered Groq pacing."""
    active_provider = provider or infer_provider(model_name)
    active_client = client
    if active_client is None:
        resolved_key = resolve_api_key(api_key, provider=active_provider)
        active_client = create_provider_client(active_provider, resolved_key)

    groups = group_questions_by_chart(questions, datasets_by_id)
    total = len(questions)
    order_map = {item.question.question_id: idx for idx, item in enumerate(questions)}
    collected: list[QuestionEvaluationResult] = []
    completed = 0

    if active_provider == "gemini" and len(groups) > 1 and request_delay_ms == 0:
        workers = min(3, len(groups))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(
                    evaluate_chart_group,
                    client=active_client,
                    model_name=model_name,
                    group_items=g_items,
                    dataset=ds,
                    charts_dir=charts_dir,
                    temperature=temperature,
                    provider=active_provider,
                )
                for ds, g_items in groups
            ]
            for fut in as_completed(futures):
                group_res = fut.result()
                for res in group_res:
                    completed += 1
                    collected.append(res)
                    if on_progress is not None:
                        on_progress(completed, total, res)
    else:
        for g_idx, (ds, g_items) in enumerate(groups, start=1):
            group_res = evaluate_chart_group(
                client=active_client,
                model_name=model_name,
                group_items=g_items,
                dataset=ds,
                charts_dir=charts_dir,
                temperature=temperature,
                provider=active_provider,
            )
            for res in group_res:
                completed += 1
                collected.append(res)
                if on_progress is not None:
                    on_progress(completed, total, res)
            if g_idx < len(groups) and request_delay_ms > 0:
                time.sleep(request_delay_ms / 1000.0)

    collected.sort(key=lambda r: order_map.get(r.question_id, 10**9))
    return collected
