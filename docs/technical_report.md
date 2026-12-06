# VISIOBENCH Technical Report
**Automated Visual Reasoning Benchmark Platform for Multimodal AI Models**
*Hackathon Track 2: Visual Problem & Model Evaluation*

---

## 1. Abstract

VISIOBENCH is an automated end-to-end evaluation platform engineered to measure the visual chart comprehension capabilities of multimodal Large Language Models (LLMs). Rather than relying on static benchmark files or LLM-self-grading, VISIOBENCH procedurally synthesizes structured datasets across five chart families, renders publication-grade Matplotlib PNG charts, generates five categories of reasoning questions, computes deterministic ground truth in Python, evaluates vision-capable models (via Google Gen AI SDK) strictly on rendered images, and aggregates accuracy, latency, and failure-mode diagnostics. All core modules and API workflows are validated through an automated 13-test `pytest` suite and live browser QA verification.

## 2. Problem Statement

As vision-language models (VLMs) are adopted for analytics, reporting, and scientific workflows, evaluating whether a model truly perceives visual geometry—or merely hallucinates plausible values—requires rigorous ground-truth verification. Public chart benchmarks suffer from static exposure (contamination), noisy crowd-sourced annotations, and coarse aggregate scores that obscure specific cognitive failure modes (such as arithmetic errors versus perceptual misreads).

## 3. Motivation

A credible model evaluation platform must decouple dataset creation from model inference, guarantee mathematically verifiable answers, preserve raw model outputs for auditability, and separate infrastructure/API errors from genuine reasoning failures. VISIOBENCH addresses these requirements in a single reproducible, self-hosted web workbench.

## 4. Objectives

1. Generate reproducible synthetic datasets across multiple chart types and difficulty tiers via configurable random seeds.
2. Render clean, collision-free chart images bound to structured tabular metadata.
3. Synthesize answerable reasoning questions spanning extrema, lookup, comparison, aggregation, and trend interpretation.
4. Independently calculate exact ground truth using NumPy and Pandas with zero LLM involvement.
5. Integrate a real multimodal vision API (`google-genai` SDK) with configurable model selection and secure environment-based API key handling.
6. Provide statistical breakdowns, failure analysis, and reproducible CSV/JSON/Markdown/ZIP exports.

## 5. Proposed Methodology

VISIOBENCH models each benchmark task as a strict tuple `(DatasetRecord, ImagePNG, QuestionItem, GroundTruthRecord)`. Question generators emit a machine-readable `spec` alongside natural-language prompts. The ground-truth engine consumes only `(DatasetRecord, spec)` to compute expected answers, acceptable aliases, tolerances, and explicit computation traces. During evaluation, the model receives only `(ImagePNG, QuestionItem.question_text)` and must infer the answer visually.

## 6. System Architecture

- **Core Pipeline (`backend/`):** Modular Python 3.12 services built with FastAPI, Pydantic v2, NumPy, Pandas, Matplotlib, Pillow, and `google-genai`.
- **Persistence & Reproducibility (`data/`, `results/`):** Every batch (`batch_<timestamp>_<hex>`) and evaluation run (`run_<timestamp>_<hex>`) is persisted with seed, model ID, timestamp, configuration, raw responses, and computed metrics.
- **Editorial Web Interface (`frontend/`):** React 18, TypeScript, Vite, and Tailwind CSS implementing a monochromatic dark editorial design (`#050505` canvas, 3D perspective hero specimen card, and 7-view research dashboard).

## 7. Dataset Generation Process

`backend/dataset_generator.py` uses `numpy.random.default_rng(seed)` to generate domain-varied datasets for:
- **Bar charts** (categorical comparisons with unit-aware domains)
- **Line charts** (monthly/quarterly/weekly progressions with controlled trend slopes and percentage bounds `<= 99.5%`)
- **Grouped bar charts** (2–3 series per category with cross-series uniqueness)
- **Pie charts** (Dirichlet-sampled percentage allocations summing to `100%` / `100.0%`)
- **Scatter plots** (labeled `P1..Pn` points with controlled positive/negative Pearson correlation)

Complexity levels (`low`, `medium`, `high`) control point density, numeric precision (multiples of 5 vs. integers vs. 1-decimal floats), and visual density. `backend/chart_generator.py` renders 160 DPI PNGs using Matplotlib's headless `Agg` backend.

## 8. Question Generation Process

`backend/question_generator.py` generates balanced questions across five categories:
1. `max_min`: Highest or lowest category/period/point.
2. `value_extraction`: Exact reading for a target key or series.
3. `comparison`: Pairwise winner (`compare_higher`), absolute difference (`abs_diff`), or range (`range_span`).
4. `aggregation`: Subset sums (`sum_selected`), series totals (`sum_series`), and series means (`mean_series`).
5. `trend_interpretation`: Overall direction (`overall_trend`), largest single-step increase (`largest_step_increase`), and scatter correlation (`scatter_correlation`).

Uniqueness validators guarantee no ties exist for extrema or step-increase queries, and trend questions are withheld from unordered categorical charts.

## 9. Ground-Truth Calculation

`backend/ground_truth.py` converts each `DatasetRecord` into a `pandas.DataFrame` and executes the deterministic operation specified in `QuestionItem.spec`. Output includes `expected_answer`, `canonical_display`, `tolerance`, `relative_tolerance`, `acceptable_aliases`, and an explicit `computation_trace` string (e.g., `|Beta(139) - Delta(92)| = 47`).

## 10. AI Model Evaluation

`backend/model_evaluator.py` interfaces with the official `google-genai` SDK (`genai.Client`). It loads the PNG image with Pillow and prompts the selected Gemini model (`gemini-3.5-flash-lite` default, or `gemini-3.5-flash`, `gemini-3.8-flash`, `gemini-3.1-flash-lite`, dynamically discovered models, or custom model ID) using a structured 2-line format (`ANSWER:` / `REASONING:`) at configurable temperature (default `0.0`). Latency is measured via `time.perf_counter()`. Missing API keys raise `MissingApiKeyError` cleanly without pretending an evaluation occurred.

## 11. Metrics

`backend/metrics.py` computes:
- **Overall Accuracy:** `correct / (correct + incorrect) * 100` (strictly excluding `api_error`, `missing_response`, and `unevaluated`).
- **Breakdowns:** Per question category, per chart type, and per complexity tier.
- **Latency Statistics:** Average, minimum, and maximum response times in milliseconds across valid model responses.
- **Failure Counts:** Aggregated occurrences by `failure_type`.

## 12. Experiments & Pipeline Validation

Because live Gemini API evaluation requires a user-provided `GEMINI_API_KEY` (no API key was provisioned in the local development environment during build), no fabricated live model accuracy scores are reported. Instead, the complete end-to-end platform was validated across two layers:

1. **Automated Unit & Integration Test Suite (`pytest -v`):** All **13/13 tests passed** in `8.16s`, covering:
   - Seed reproducibility and all 5 chart types × 3 complexity levels (`test_dataset_and_charts.py`)
   - 160 DPI PNG creation in both `publication_light` and `editorial_dark` themes (`test_dataset_and_charts.py`)
   - All 5 question categories generated on a 10-chart / 50-question batch (`test_questions_and_gt.py`)
   - Independent Pandas/NumPy ground-truth verification (`test_questions_and_gt.py`)
   - Numerical formatting/tolerance, guarded label conflict rejection, and trend opposition checks (`test_answer_checker.py`)
   - Missing API key error handling, mocked Gemini API error (`429 RESOURCE_EXHAUSTED`) & empty-response isolation, accuracy denominator exclusion, and CSV/Markdown/ZIP exports (`test_evaluator_and_metrics.py`)
   - Full FastAPI `TestClient` lifecycle (`test_api.py`)
2. **Live Application & Browser QA Verification:**
   - Generated a 10-chart, 50-question reproducible batch (`batch_20261206_123415_eea154`, `seed=42`, `medium` complexity) and visually inspected rendered PNGs.
   - Verified the running server (`http://127.0.0.1:8000`) across all views at `1440×900` with 48 HTTP requests, `0` failed requests, and `0` console errors, including live UI generation of an additional 5-chart / 20-question batch (`seed=101`).

## 13. Results

- **Pipeline Validation Result:** `13 / 13` automated tests passed; live web UI verified across all 7 pages and landing specimen view with zero runtime errors.
- **Live AI Model Benchmark Results:** Pending execution with a live `GEMINI_API_KEY` (the application displays explicit setup instructions and an empty state until a real evaluation run is executed).

## 14. Failure Analysis Framework

When live evaluations run, `answer_checker.py` and `metrics.py` automatically classify incorrect answers into `numerical_reading_error`, `arithmetic_or_aggregation_error`, `wrong_category_selection`, `trend_misinterpretation`, `magnitude_or_scale_error`, and `unparseable_or_ambiguous_response`. The Failure Analysis UI pairs each failed item with its chart PNG, expected ground-truth trace, parsed answer, and complete raw model response.

## 15. Limitations

- Synthetic charts currently represent clean Matplotlib plots rather than noisy real-world web screenshots or multi-panel infographics.
- Single-turn evaluation tests direct visual perception without external Python/calculator tool-calling by the evaluated model.
- Pie charts represent normalized percentage shares rather than arbitrary unnormalized raw counts.

## 16. Future Scope

- Side-by-side multi-model leaderboard comparing Gemini Flash, Pro, and open-weight VLMs on identical seeds.
- Visual perturbation suite (low-DPI compression, rotated labels, truncated axes) to test robustness.
- Multi-turn agentic chart reasoning comparisons.

## 17. Conclusion

VISIOBENCH delivers a complete, reproducible, and visually refined Track 2 benchmark platform. By enforcing strict independence between dataset/ground-truth calculation and multimodal vision inference—and separating transport/API failures from reasoning metrics—VISIOBENCH provides a trustworthy foundation for diagnosing how AI models truly see and reason about visual charts.
