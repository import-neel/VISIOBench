"""Answer normalization, comparison, and failure-mode classification."""

from __future__ import annotations

import re
from dataclasses import dataclass
from backend.models import DatasetRecord, GroundTruthRecord


@dataclass
class CheckResult:
    is_correct: bool
    parsed_answer: str
    mismatch_reason: str | None = None
    failure_type: str | None = None
    numeric_error: float | None = None


_ANSWER_LINE_RE = re.compile(r"(?:^|\n)\s*(?:final\s+)?answer\s*[:\-]\s*(.+)", re.IGNORECASE)
_NUMBER_RE = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?")
_PERCENT_OR_UNIT_RE = re.compile(r"(?:\$|€|£|%|ms|mwh|usd|units?|ops/s|k\b|m\b)", re.IGNORECASE)


def extract_answer_text(raw_response: str) -> str:
    """Extract the concise final answer from raw model output while keeping it clean."""
    if not raw_response or not raw_response.strip():
        return ""
    text = raw_response.strip()
    match = _ANSWER_LINE_RE.search(text)
    if match:
        candidate = match.group(1).strip()
        # Strip inline markdown emphasis or trailing period
        candidate = candidate.strip("*_`\"' ")
        return candidate.rstrip(".")
    # Otherwise take the first non-empty line or final line if multi-line
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) == 1:
        return lines[0].strip("*_`\"' ").rstrip(".")
    # Prefer a short concluding line if the first line looks like prose
    for ln in reversed(lines):
        if len(ln) <= 80:
            return ln.strip("*_`\"' ").rstrip(".")
    return lines[0].strip("*_`\"' ").rstrip(".")


def normalize_text(text: str) -> str:
    """Lowercase, strip markdown/quotes/punctuation edges, and collapse whitespace."""
    cleaned = text.strip().lower()
    cleaned = cleaned.strip("*_`\"'()[]")
    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = cleaned.rstrip(".,;:!?")
    return cleaned


def parse_number(text: str) -> float | None:
    """Parse a numeric value from normalized answer text; reject ambiguous multi-number text."""
    if not text:
        return None
    cleaned = _PERCENT_OR_UNIT_RE.sub("", text).strip()
    matches = _NUMBER_RE.findall(cleaned)
    if not matches:
        return None
    if len(matches) == 1:
        try:
            return float(matches[0].replace(",", ""))
        except ValueError:
            return None
    # If the answer explicitly states an equation like "45 + 30 = 75", prefer the RHS after '='
    if "=" in cleaned:
        rhs = cleaned.split("=")[-1]
        rhs_matches = _NUMBER_RE.findall(rhs)
        if len(rhs_matches) == 1:
            try:
                return float(rhs_matches[0].replace(",", ""))
            except ValueError:
                return None
    return None


def _classify_numeric_failure(
    pred: float,
    expected: float,
    category: str,
) -> tuple[str, str]:
    diff = pred - expected
    abs_diff = abs(diff)
    if category == "value_extraction":
        return (
            "numerical_reading_error",
            f"Extracted {pred:g} instead of {expected:g} (delta {diff:+g}).",
        )
    if category in ("aggregation", "comparison"):
        return (
            "arithmetic_or_aggregation_error",
            f"Computed {pred:g} instead of {expected:g} (delta {diff:+g}).",
        )
    if abs_diff > max(10.0, abs(expected) * 0.5):
        return (
            "magnitude_or_scale_error",
            f"Substantial magnitude mismatch: predicted {pred:g} vs expected {expected:g}.",
        )
    return (
        "numerical_reading_error",
        f"Predicted {pred:g} vs expected {expected:g} (delta {diff:+g}).",
    )


def check_answer(
    raw_response: str,
    ground_truth: GroundTruthRecord,
    dataset: DatasetRecord | None = None,
) -> CheckResult:
    """Compare raw model response against independent ground truth."""
    parsed = extract_answer_text(raw_response)
    if not parsed:
        return CheckResult(
            is_correct=False,
            parsed_answer="",
            mismatch_reason="Model response was empty or contained no extractable answer.",
            failure_type="unparseable_or_ambiguous_response",
        )

    if ground_truth.answer_type == "number":
        expected_num = float(ground_truth.expected_answer)
        pred_num = parse_number(parsed)
        if pred_num is None:
            # Try parsing from concluding clause if parsed had extra explanation
            pred_num = parse_number(raw_response.splitlines()[-1]) if raw_response.splitlines() else None
        if pred_num is None:
            return CheckResult(
                is_correct=False,
                parsed_answer=parsed,
                mismatch_reason=f"Could not parse an unambiguous numeric value from '{parsed}'.",
                failure_type="unparseable_or_ambiguous_response",
            )

        allowed = max(
            ground_truth.tolerance,
            abs(expected_num) * ground_truth.relative_tolerance,
        )
        err = round(pred_num - expected_num, 4)
        if abs(err) <= allowed + 1e-9:
            return CheckResult(
                is_correct=True,
                parsed_answer=f"{pred_num:g}",
                numeric_error=err,
            )

        ftype, reason = _classify_numeric_failure(pred_num, expected_num, ground_truth.category)
        return CheckResult(
            is_correct=False,
            parsed_answer=f"{pred_num:g}",
            mismatch_reason=reason,
            failure_type=ftype,
            numeric_error=err,
        )

    # Text or categorical label checking
    norm_pred = normalize_text(parsed)
    expected_str = str(ground_truth.expected_answer)
    norm_expected = normalize_text(expected_str)

    valid_targets = [norm_expected] + [normalize_text(a) for a in ground_truth.acceptable_aliases if a]
    # Remove duplicates while preserving order
    valid_targets = list(dict.fromkeys(valid_targets))

    if norm_pred in valid_targets:
        return CheckResult(is_correct=True, parsed_answer=parsed)

    # Guarded token matching: allow short sentence like "The highest is North"
    # ONLY if no conflicting candidate labels from the same chart appear in the sentence.
    all_chart_labels: list[str] = []
    if dataset is not None:
        all_chart_labels = [normalize_text(str(x)) for x in dataset.x_values]

    if ground_truth.answer_type == "label" and all_chart_labels:
        mentioned = [
            lbl
            for lbl in all_chart_labels
            if re.search(rf"(?<![a-z0-9]){re.escape(lbl)}(?![a-z0-9])", norm_pred)
        ]
        if len(mentioned) == 1 and mentioned[0] == norm_expected:
            return CheckResult(is_correct=True, parsed_answer=parsed)
        if len(mentioned) == 1 and mentioned[0] != norm_expected:
            return CheckResult(
                is_correct=False,
                parsed_answer=parsed,
                mismatch_reason=f"Selected label '{mentioned[0]}' instead of expected '{expected_str}'.",
                failure_type="wrong_category_selection",
            )
        if len(mentioned) > 1:
            return CheckResult(
                is_correct=False,
                parsed_answer=parsed,
                mismatch_reason=f"Ambiguous label response mentioning multiple chart items ({', '.join(mentioned)}) instead of '{expected_str}'.",
                failure_type="unparseable_or_ambiguous_response",
            )

    # Trend / correlation text check with explicit opposition detection
    if ground_truth.category == "trend_interpretation":
        for alias in valid_targets:
            if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", norm_pred):
                # Make sure opposite word is not also present (e.g. "not increasing, it is decreasing")
                opposites = (
                    ["decreasing", "decrease", "downward", "negative", "falling"]
                    if norm_expected in ("increasing", "positive")
                    else ["increasing", "increase", "upward", "positive", "rising"]
                )
                has_opposite = any(
                    re.search(rf"(?<![a-z0-9]){re.escape(opp)}(?![a-z0-9])", norm_pred)
                    for opp in opposites
                )
                if not has_opposite:
                    return CheckResult(is_correct=True, parsed_answer=parsed)

        return CheckResult(
            is_correct=False,
            parsed_answer=parsed,
            mismatch_reason=f"Trend/interval mismatch: answered '{parsed}' vs expected '{expected_str}'.",
            failure_type="trend_misinterpretation",
        )

    return CheckResult(
        is_correct=False,
        parsed_answer=parsed,
        mismatch_reason=f"Answer '{parsed}' did not match expected '{expected_str}'.",
        failure_type="wrong_category_selection" if ground_truth.answer_type == "label" else "unparseable_or_ambiguous_response",
    )
