"""Tests for numerical and text answer normalization and comparison."""

from __future__ import annotations

from backend.answer_checker import check_answer
from backend.dataset_generator import generate_single_dataset
from backend.models import GroundTruthRecord


def _num_gt(expected: float, tol: float = 0.5, category: str = "value_extraction") -> GroundTruthRecord:
    return GroundTruthRecord(
        question_id="q1",
        chart_id="c1",
        category=category,  # type: ignore[arg-type]
        question_text="What is the value?",
        answer_type="number",
        expected_answer=expected,
        canonical_display=str(expected),
        tolerance=tol,
        relative_tolerance=0.015,
        computation_trace="test",
    )


def test_numerical_checking_formats_and_tolerances():
    gt = _num_gt(1250.5, tol=0.5)
    assert check_answer("ANSWER: 1,250.5\nREASONING: Read from bar.", gt).is_correct is True
    assert check_answer("ANSWER: $1,250.5M", gt).is_correct is True
    assert check_answer("ANSWER: 1255.0", gt).is_correct is True  # within 1.5% (18.75)
    bad = check_answer("ANSWER: 980", gt)
    assert bad.is_correct is False
    assert bad.failure_type == "numerical_reading_error"

    empty = check_answer("   ", gt)
    assert empty.is_correct is False
    assert empty.failure_type == "unparseable_or_ambiguous_response"


def test_label_checking_rejects_conflicting_labels():
    ds = generate_single_dataset("lbl_c", "b1", "bar", "low", seed=12)
    winner = str(ds.x_values[0])
    other = str(ds.x_values[1])
    gt = GroundTruthRecord(
        question_id="q_lbl",
        chart_id="lbl_c",
        category="max_min",
        question_text="Which has the highest value?",
        answer_type="label",
        expected_answer=winner,
        canonical_display=winner,
        computation_trace="test",
    )

    assert check_answer(f"ANSWER: {winner.lower()} ", gt, dataset=ds).is_correct is True
    assert check_answer(f"ANSWER: The highest is {winner}.", gt, dataset=ds).is_correct is True

    # Must reject when another label is selected or both labels are mentioned ambiguously
    wrong = check_answer(f"ANSWER: {other}", gt, dataset=ds)
    assert wrong.is_correct is False
    assert wrong.failure_type == "wrong_category_selection"

    ambiguous = check_answer(f"ANSWER: {winner} is lower than {other}", gt, dataset=ds)
    assert ambiguous.is_correct is False
    assert ambiguous.failure_type == "unparseable_or_ambiguous_response"


def test_trend_aliases_and_opposition_guard():
    gt = GroundTruthRecord(
        question_id="q_tr",
        chart_id="c_tr",
        category="trend_interpretation",
        question_text="Overall trend?",
        answer_type="text",
        expected_answer="increasing",
        canonical_display="increasing",
        acceptable_aliases=["increasing", "upward", "rising"],
        computation_trace="test",
    )
    assert check_answer("ANSWER: Upward trend", gt).is_correct is True
    assert check_answer("ANSWER: decreasing", gt).is_correct is False
    # Guard against "not increasing, it is decreasing"
    assert check_answer("ANSWER: not increasing, it is decreasing", gt).is_correct is False

    gt_step = GroundTruthRecord(
        question_id="q_step",
        chart_id="c_tr",
        category="trend_interpretation",
        question_text="Largest step?",
        answer_type="text",
        expected_answer="Feb to Mar",
        canonical_display="Feb to Mar",
        acceptable_aliases=["Feb to Mar", "Feb-Mar", "Feb -> Mar"],
        computation_trace="test",
    )
    assert check_answer("ANSWER: Feb -> Mar", gt_step).is_correct is True
    assert check_answer("ANSWER: Jan to Feb", gt_step).is_correct is False
