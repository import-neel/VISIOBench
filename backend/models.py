"""Pydantic data schemas for VISIOBENCH datasets, questions, ground truth, and evaluations."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field

ChartType = Literal["bar", "line", "grouped_bar", "pie", "scatter"]
ComplexityLevel = Literal["low", "medium", "high"]
QuestionCategory = Literal[
    "max_min",
    "value_extraction",
    "comparison",
    "aggregation",
    "trend_interpretation",
]
AnswerType = Literal["number", "text", "label"]
EvaluationStatus = Literal[
    "correct",
    "incorrect",
    "api_error",
    "missing_response",
    "unevaluated",
]


class SeriesData(BaseModel):
    name: str
    values: list[float]


class DatasetRecord(BaseModel):
    chart_id: str
    batch_id: str
    chart_type: ChartType
    complexity: ComplexityLevel
    seed: int
    title: str
    x_label: str
    y_label: str
    unit: str = ""
    x_values: list[str | float | int]
    series: list[SeriesData]
    records: list[dict[str, Any]]
    metadata: dict[str, Any] = Field(default_factory=dict)
    image_filename: str = ""
    image_path: str = ""
    created_at: str = ""


class QuestionItem(BaseModel):
    question_id: str
    chart_id: str
    batch_id: str
    chart_type: ChartType
    complexity: ComplexityLevel
    category: QuestionCategory
    question_text: str
    answer_type: AnswerType
    spec: dict[str, Any]


class GroundTruthRecord(BaseModel):
    question_id: str
    chart_id: str
    category: QuestionCategory
    question_text: str
    answer_type: AnswerType
    expected_answer: str | float | int
    canonical_display: str
    unit: str = ""
    tolerance: float = 0.0
    relative_tolerance: float = 0.0
    acceptable_aliases: list[str] = Field(default_factory=list)
    computation_trace: str
    relevant_data: dict[str, Any] = Field(default_factory=dict)


class QuestionBundleItem(BaseModel):
    question: QuestionItem
    ground_truth: GroundTruthRecord


class DatasetBatch(BaseModel):
    batch_id: str
    created_at: str
    seed: int
    complexity: ComplexityLevel
    num_charts: int
    num_points: int | None = None
    chart_types: list[ChartType]
    datasets: list[DatasetRecord]
    questions: list[QuestionBundleItem]


class GenerateBenchmarkRequest(BaseModel):
    num_charts: int = Field(default=10, ge=1, le=50)
    chart_types: list[ChartType] = Field(
        default_factory=lambda: ["bar", "line", "grouped_bar", "pie", "scatter"]
    )
    num_points: int | None = Field(default=None, ge=3, le=16)
    complexity: ComplexityLevel = "medium"
    seed: int = 42
    questions_per_chart: int = Field(default=4, ge=1, le=6)
    chart_theme: Literal["editorial_dark", "publication_light"] = "publication_light"


class EvaluationConfig(BaseModel):
    batch_id: str | None = None
    provider: Literal["auto", "gemini", "groq"] = "auto"
    model_name: str = "gemini-3.5-flash-lite"
    question_ids: list[str] | None = None
    max_questions: int | None = Field(default=None, ge=1, le=500)
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    request_delay_ms: int = Field(default=500, ge=0, le=10000)


class QuestionEvaluationResult(BaseModel):
    question_id: str
    chart_id: str
    chart_type: ChartType
    complexity: ComplexityLevel
    category: QuestionCategory
    question_text: str
    answer_type: AnswerType
    expected_answer: str
    unit: str = ""
    raw_model_response: str = ""
    parsed_model_answer: str = ""
    status: EvaluationStatus
    is_correct: bool | None = None
    latency_ms: float | None = None
    error_message: str | None = None
    mismatch_reason: str | None = None
    failure_type: str | None = None
    numeric_error: float | None = None
    computation_trace: str = ""
    image_filename: str = ""


class CategoryMetrics(BaseModel):
    category: str
    total: int
    evaluated: int
    correct: int
    incorrect: int
    api_errors: int
    missing_responses: int
    unevaluated: int
    accuracy: float | None = None
    avg_latency_ms: float | None = None


class ChartTypeMetrics(BaseModel):
    chart_type: str
    total: int
    evaluated: int
    correct: int
    incorrect: int
    api_errors: int
    missing_responses: int
    unevaluated: int
    accuracy: float | None = None
    avg_latency_ms: float | None = None


class ComplexityMetrics(BaseModel):
    complexity: str
    total: int
    evaluated: int
    correct: int
    incorrect: int
    accuracy: float | None = None


class FailurePatternSummary(BaseModel):
    pattern: str
    count: int
    description: str
    example_question_ids: list[str] = Field(default_factory=list)


class BenchmarkMetrics(BaseModel):
    total_questions: int
    evaluated_valid: int
    correct_count: int
    incorrect_count: int
    api_error_count: int
    missing_response_count: int
    unevaluated_count: int
    overall_accuracy: float | None = None
    avg_latency_ms: float | None = None
    min_latency_ms: float | None = None
    max_latency_ms: float | None = None
    by_category: list[CategoryMetrics]
    by_chart_type: list[ChartTypeMetrics]
    by_complexity: list[ComplexityMetrics]
    failure_patterns: list[FailurePatternSummary]


class BenchmarkRun(BaseModel):
    run_id: str
    batch_id: str
    provider: str = "gemini"
    model_name: str
    status: Literal["running", "completed", "completed_with_errors", "failed"]
    created_at: str
    completed_at: str | None = None
    config: dict[str, Any]
    total_questions: int
    completed_questions: int
    charts_total: int = 0
    charts_completed: int = 0
    results: list[QuestionEvaluationResult] = Field(default_factory=list)
    metrics: BenchmarkMetrics | None = None
    error_summary: str | None = None
