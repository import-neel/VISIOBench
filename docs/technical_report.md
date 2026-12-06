# VISIOBENCH Technical Report
**Automated Visual Reasoning Benchmark Platform for Multimodal AI Models**
*Hackathon Track 2: Visual Problem & Model Evaluation*
*Team: Abdeali, Farhan, Neelavo, Shaurya*

---

## 1. Abstract

VISIOBENCH is an automated end-to-end visual reasoning evaluation platform built to measure how reliably multimodal Large Language Models (LLMs) perceive and reason over quantitative charts. Rather than relying on static benchmark files or LLM-as-a-judge grading, VISIOBENCH procedurally synthesizes structured datasets across five chart families, renders publication-grade 160-DPI Matplotlib PNGs, generates five categories of verifiable reasoning questions, calculates deterministic ground truth in Python, evaluates **Google Gemini** and **Groq Vision** models strictly on chart images using per-chart grouped batching, holds partial results until every chart finishes scanning, and surfaces granular failure-mode diagnostics. The platform is validated through a **17-test `pytest` suite** and live browser/API verification.

## 2. Problem Statement

As vision-language models (VLMs) are adopted for analytics, reporting, and scientific workflows, evaluating whether a model genuinely reads visual geometry—or guesses plausible answers—requires verifiable evaluation pipelines. Existing public chart datasets risk training-data contamination, aggregate metrics hide failure causes (visual misreading vs. arithmetic errors vs. transport failures), and naive one-question-per-request evaluation loops rapidly exhaust free-tier RPM/TPM limits by resending identical images repeatedly.

## 3. System Objectives

1. Generate reproducible synthetic datasets across multiple chart types and complexity tiers via deterministic random seeds.
2. Render clean, collision-free chart images bound to structured tabular metadata.
3. Synthesize unambiguous reasoning questions spanning extrema, value lookup, comparison, aggregation, and trend interpretation.
4. Independently compute exact ground truth in Python (`NumPy`/`Pandas`) with zero LLM involvement.
5. Support **Google Gemini** (`google-genai` SDK) and **Groq Vision** (`qwen/qwen3.8-27b` over `httpx`), including **Head-to-Head Comparison**, per-chart grouped prompting, and rate-limit / quota protection.
6. Provide multi-user SQLite authentication with isolated per-user workspaces, held-until-complete result reporting, failure diagnostics, and CSV/JSON/Markdown/ZIP exports.

## 4. Architecture & Data Flow

VISIOBENCH models each benchmark task as `(DatasetRecord, ImagePNG, QuestionItem, GroundTruthRecord)`:

- **Backend (`backend/`):** Modular Python 3.12 services built on FastAPI, Pydantic v2, NumPy, Pandas, Matplotlib (`Agg`), Pillow, SQLite (`backend/auth.py`), `google-genai`, and `httpx`.
- **Per-Chart Grouped Evaluation (`backend/model_evaluator.py`):** Groups selected questions by `chart_id` (`evaluate_chart_group`), sends one crisp 160-DPI chart PNG with all numbered questions for that chart in JSON mode, validates indices, and falls back to `evaluate_single_question` if an answer is missing. Gemini runs chart groups concurrently (`ThreadPoolExecutor`); Groq executes sequentially to avoid multi-thread 429 collisions on tight ITPM limits while honoring `retry-after` headers and failing fast on daily TPD limits (`x-should-retry: false`).
- **Held-Until-Complete Execution (`backend/api.py`):** While `status == "running"`, `_execute_evaluation_run` updates only `charts_completed` and `completed_questions`, revealing metrics and per-question results together once scanning completes across all charts.
- **Editorial Web Interface (`frontend/`):** React 18, TypeScript, Vite 6, and Tailwind CSS v4 with Dark/Light themes, an interactive chart/math hover backdrop (`InteractiveChartBackdrop.tsx`), sign-in/register modal (`AuthModal.tsx`), and 7 dashboard pages.

## 5. Dataset, Question & Ground-Truth Pipeline

- **Datasets (`backend/dataset_generator.py`):** Uses `numpy.random.default_rng(seed)` across `bar`, `line`, `grouped_bar`, `pie`, and `scatter` charts at `low`, `medium`, and `high` complexity levels, enforcing strict uniqueness on extrema and step changes.
- **Questions (`backend/question_generator.py`):** Emits balanced questions across `max_min`, `value_extraction`, `comparison`, `aggregation`, and `trend_interpretation`.
- **Ground Truth (`backend/ground_truth.py`):** Computes `expected_answer`, `canonical_display`, tolerances, acceptable aliases, and explicit `computation_trace` strings strictly in Python.

## 6. Answer Checking & Metrics

`backend/answer_checker.py` normalizes numeric formatting, enforces calibrated tolerances (`0.25–0.6` units or `1.5–2%`), rejects ambiguous multi-number guesses without `ANSWER:`/`=`, performs guarded label matching, and enforces trend opposition safeguards. `backend/metrics.py` separates reasoning accuracy from transport failures:

$$\text{Accuracy} = \frac{\text{Correct}}{\text{Correct} + \text{Incorrect}} \times 100\%$$

(`api_error`, `missing_response`, and `unevaluated` records are tracked separately.)

## 7. Failure Analysis & Automated Validation

- **Automated Test Suite (`pytest -v`):** **17 / 17 tests passing** across dataset determinism, PNG rendering, 5-category question coverage, independent Pandas/NumPy ground truth, tolerance/label/trend checking, mocked Gemini and Groq evaluation, per-chart batching and missing-item fallback, Groq `retry-after` and daily TPD fast-fail logic, auth registration/login/workspace isolation/reset, and end-to-end FastAPI endpoints.
- **Failure Taxonomy:** Automatically categorizes errors into `numerical_reading_error`, `arithmetic_or_aggregation_error`, `wrong_category_selection`, `trend_misinterpretation`, `magnitude_or_scale_error`, and `unparseable_or_ambiguous_response`.

## 8. Limitations & Future Scope

- Synthetic charts model clean quantitative plots rather than noisy/skewed document scans.
- Single-turn evaluation tests direct visual chart reasoning without external code-execution tools.
- Future extensions include multi-panel dashboards, visual perturbation stress tests (noise/rotation/low-DPI), and expanded vision model leaderboards.
