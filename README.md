<div align="center">

# VISIOBench (v1.0.0)

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](#prerequisites)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](#system-architecture)
[![React 18](https://img.shields.io/badge/Frontend-React%2018%20%2B%20TypeScript-61DAFB.svg)](#system-architecture)
[![Providers](https://img.shields.io/badge/Providers-Google%20Gemini%20%7C%20Groq%20Vision-a3e635.svg)](#provider-execution--fault-isolation-flow)
[![Tests](https://img.shields.io/badge/Pytest-17%2F17%20Passing-22c55e.svg)](#running-automated-tests)
[![License: MIT](https://img.shields.io/badge/License-MIT-purple.svg)](LICENSE)

<br/>

```text
██╗   ██╗ ██╗ ███████╗ ██╗  ██████╗  ██████╗  ███████╗ ███╗   ██╗  ██████╗ ██╗  ██╗
██║   ██║ ██║ ██╔════╝ ██║ ██╔═══██╗ ██╔══██╗ ██╔════╝ ████╗  ██║ ██╔════╝ ██║  ██║
██║   ██║ ██║ ███████╗ ██║ ██║   ██║ ██████╔╝ █████╗   ██╔██╗ ██║ ██║      ███████║
╚██╗ ██╔╝ ██║ ╚════██║ ██║ ██║   ██║ ██╔══██╗ ██╔══╝   ██║╚██╗██║ ██║      ██╔══██║
 ╚████╔╝  ██║ ███████║ ██║ ╚██████╔╝ ██████╔╝ ███████╗ ██║ ╚████║ ╚██████╗ ██║  ██║
  ╚═══╝   ╚═╝ ╚══════╝ ╚═╝  ╚═════╝  ╚═════╝  ╚══════╝ ╚═╝  ╚═══╝  ╚═════╝ ╚═╝  ╚═╝
```
**Visual Intelligence, Measured.**

</div>

---

## Overview

**VISIOBench** is a reproducible, end-to-end automated visual reasoning benchmark platform designed to measure how accurately vision-capable multimodal AI models read, ground, and quantitatively reason over charts.

Evaluating chart comprehension with static public datasets or LLM-as-a-judge pipelines introduces benchmark memorization, circular grading bias, and opaque aggregate metrics. VISIOBench addresses these gaps by procedurally synthesizing seeded tabular datasets, rendering clean 160-DPI Matplotlib PNG charts, generating structured multi-category questions, computing exact ground truth deterministically in Python, evaluating **Google Gemini** and **Groq Vision** strictly on rendered chart images, and isolating failures with zero score fabrication.

- **Synthetic Generation Engine (`backend/dataset_generator.py`, `backend/chart_generator.py`)**: Deterministically produces tabular datasets using `numpy.random.default_rng(seed)` and renders collision-free PNG charts in **Publication Light** and **Editorial Dark** styles.
- **Deterministic Ground Truth (`backend/question_generator.py`, `backend/ground_truth.py`)**: Synthesizes unambiguous queries across five reasoning categories and computes canonical answers, tolerances, and step-by-step computation traces strictly in Python using Pandas and NumPy.
- **Dual-Provider Evaluation (`backend/model_evaluator.py`, `backend/answer_checker.py`)**: Evaluates Google Gemini (`google-genai`) and Groq Vision (`httpx`) independently or head-to-head using per-chart grouped prompting, tolerance-aware scoring, and strict API error separation.
- **Isolated Research Workbench (`backend/api.py`, `backend/auth.py`, `frontend/`)**: Provides SQLite-backed multi-user workspaces, held-until-complete live execution progress, six-class failure diagnostics, and CSV, JSON, Markdown, and ZIP exports.

---

## Benchmark Engine & Evaluation Methodology

### Procedural Data & Tie-Prevention Constraints
Static benchmarks frequently leak into foundation model pretraining corpora. VISIOBench generates fresh datasets on demand from configurable seeds, chart types, point counts, and complexity tiers (`low`, `medium`, `high`). Uniqueness guards enforce distinct category values, non-tying extrema (`max` and `min`), unique consecutive step increases in line series, and bounded percentage domains.

### Per-Chart Grouped Prompting & Fallback
Evaluating questions one by one against multimodal models repeatedly transmits identical image payloads and exhausts free-tier rate limits prematurely. VISIOBench groups all questions sharing a `chart_id` into a single structured JSON vision request (`evaluate_chart_group`), reducing redundant image encoding and request volume. If a provider omits any question index or fails JSON parsing, the evaluator automatically falls back to `evaluate_single_question` for the missing items.

### Tolerance-Aware Scoring & Error Isolation
Answers are graded by `check_answer` in `backend/answer_checker.py` using three deterministic strategies:
- **Numeric Responses**: Strips thousand separators, currency symbols (`$`, `€`, `£`), and unit tokens (`%`, `ms`, `MWh`, `usd`, `ops/s`, `k`, `m`), rejects ambiguous multi-number text without an explicit `ANSWER:` or `=` conclusion, and checks calibrated bounds `max(tolerance, |expected| * relative_tolerance)`.
- **Label Responses**: Performs case- and whitespace-normalized matching alongside guarded substring checks that reject responses mentioning conflicting labels from the same chart.
- **Trend & Correlation Responses**: Matches canonical directional phrases and explicit aliases while verifying no opposing directional terms appear in the response.

Reasoning accuracy strictly excludes transport or provider failures (`api_error`, `missing_response`, and `unevaluated`):

```text
Accuracy (%) = (Correct / (Correct + Incorrect)) * 100
```

### Rate-Limit, Quota & Fault Protection
During live runs, Gemini chart groups execute concurrently via `ThreadPoolExecutor` (up to 3 workers when `request_delay_ms == 0`), whereas Groq runs execute sequentially to avoid concurrent `429` collisions against per-minute token limits. Transient `429`/`503` responses parse `retry-after`, `x-ratelimit-reset-*` headers, and error durations automatically, while daily quota caps (`TPD`/`RPD`), `x-should-retry: false`, zero-credit errors, and `401` authentication failures fast-fail and mark remaining items as `unevaluated`. While `status == "running"`, partial accuracy and per-question metrics are held until every chart completes scanning.

---

## Benchmark Coverage & Taxonomy

### Supported Chart Families & Complexity Tiers

| Chart Type | Low Complexity | Medium Complexity | High Complexity |
|---|---|---|---|
| **Bar** | 4-5 categories, multiples of 5 | 6-8 categories, distinct integers | 8-11 categories, 1-decimal floats |
| **Line** | 4-5 time steps, smooth steps | 6-8 time steps, controlled noise | 8-11 time steps, decimals and noise |
| **Grouped Bar** | 3-4 groups x 2 series | 4-6 groups x 2 series | 5-7 groups x 3 series (decimals) |
| **Pie** | 4-5 slices summing to 100% | 5-6 slices summing to 100% | 6-7 slices summing to 100.0% |
| **Scatter** | 4-5 labeled points (`P1..Pn`), low noise | 6-8 points, moderate noise | 8-11 points, decimals and higher dispersion |

### Question Reasoning Categories
Every generated chart is paired with verifiable questions drawn across five balanced categories:
1. **`max_min`**: Extrema identification (`extrema_label`).
2. **`value_extraction`**: Exact point, bar, or slice lookup (`value_at`).
3. **`comparison`**: Pairwise ranking (`compare_higher`), absolute differences (`abs_diff`), and full range spans (`range_span`).
4. **`aggregation`**: Subset sums (`sum_selected`), full-series totals (`sum_series`), and arithmetic averages (`mean_series`).
5. **`trend_interpretation`**: Endpoint direction (`overall_trend`), largest consecutive step gain (`largest_step_increase`), and scatter Pearson correlation sign (`scatter_correlation`).

### Automated Failure-Mode Taxonomy
Incorrect reasoning outputs are automatically categorized into six diagnostic failure classes:
- `numerical_reading_error` - Inaccurate value read from bar heights, line markers, or data labels.
- `arithmetic_or_aggregation_error` - Miscalculated sum, mean, or pairwise difference from chart values.
- `wrong_category_selection` - Selected an incorrect category, period, or data point for extrema or comparisons.
- `trend_misinterpretation` - Misidentified overall slope, correlation sign, or largest consecutive step change.
- `magnitude_or_scale_error` - Misread chart scale or order of magnitude by a wide margin.
- `unparseable_or_ambiguous_response` - Empty, unparseable, or conflicting multi-label/multi-number output.

---

## System Architecture

### Project Structure

```mermaid
graph TD
    Root["VISIOBench Repository"]

    Root --> Backend["backend/ Core Python Package"]
    Root --> Frontend["frontend/ React & TypeScript UI"]
    Root --> Tests["tests/ Pytest Validation Suite"]
    Root --> Docs["docs/ Technical Documentation"]
    Root --> Config["Packaging & Deployment Files"]

    Backend --> B1["api.py: FastAPI Server & SPA Host"]
    Backend --> B2["pipeline.py: Batch Generation Orchestrator"]
    Backend --> B3["dataset_generator.py & chart_generator.py"]
    Backend --> B4["question_generator.py & ground_truth.py"]
    Backend --> B5["model_evaluator.py & answer_checker.py"]
    Backend --> B6["metrics.py, auth.py & storage.py"]

    Frontend --> F1["App.tsx & api/client.ts"]
    Frontend --> F2["components/: Hero, AuthModal, Backdrop"]
    Frontend --> F3["pages/: 7 Workbench Views"]

    Tests --> T1["Unit Tests: Checker, Dataset, GT, Evaluator"]
    Tests --> T2["Integration Tests: Auth & FastAPI API"]

    Docs --> D1["ARCHITECTURE.md & CONTRIBUTING.md"]
    Docs --> D2["docs/: methodology, technical_report, demo_script"]
    Config --> C1["pyproject.toml, Dockerfile, render.yaml"]
    Config --> C2[".github/workflows/ci.yml"]
```

### End-to-End Evaluation Workflow

```mermaid
flowchart LR
    User(["Researcher / User"]) --> UI["React Workbench & FastAPI"]
    UI --> Gen["Seeded Dataset Engine (NumPy & Pandas)"]

    Gen --> Render["160-DPI PNG Renderer (Matplotlib Agg)"]
    Gen --> QGen["5-Category Question Synthesizer"]
    Gen --> GT["Independent Ground Truth (Exact Value + Trace)"]

    Render --> Eval["Visual-Only Grouped Prompting (Gemini SDK & Groq Vision)"]
    QGen --> Eval

    Eval --> Check["Tolerance & Guarded Answer Checker"]
    GT --> Check

    Check --> Metrics["Held-Until-Complete Metrics, Failure Taxonomy & Exports"]
```

### Provider Execution & Fault-Isolation Flow

```mermaid
flowchart TD
    Start(["POST /api/evaluations/run"]) --> Auth["Resolve Workspace & Provider Key"]
    Auth --> Group["Group Questions by chart_id"]

    Group --> Branch{"Active Provider"}
    Branch -->|"Gemini (0ms delay)"| Par["Concurrent Execution via ThreadPoolExecutor (up to 3 workers)"]
    Branch -->|"Groq or Delayed Run"| Seq["Sequential Execution Paced per Chart Group"]

    Par --> Call["Grouped JSON Vision Request"]
    Seq --> Call

    Call -->|"All Indices Present"| Score["Score Against Ground Truth"]
    Call -->|"Missing Index or Bad JSON"| Fallback["Single-Question Fallback"]
    Fallback --> Score

    Call -->|"429 / 503 Transient"| Retry["Parse retry-after Headers & Retry"]
    Retry --> Call

    Call -->|"TPD/RPD Cap, 401, No Credits"| FastFail["Fast-Fail & Mark Remaining as unevaluated"]

    Score --> Final["Aggregate Metrics & Persist Run (Exclude api_error)"]
    FastFail --> Final
```

---

## Setup and Installation

### Prerequisites
- Python `3.11` or higher
- Node.js `18` or higher (for building the React frontend)
- Git installed and available in the system `PATH`
- API key(s) for **Google Gemini** (`GEMINI_API_KEY`) and/or **Groq** (`GROQ_API_KEY`)

### Installation Instructions

1. **Clone the repository:**
   ```bash
   git clone https://github.com/import-neel/VISIOBench.git
   cd VISIOBench
   ```

2. **Create a virtual environment and install Python dependencies:**
   ```bash
   python -m venv .venv
   ```
   ```powershell
   # Windows PowerShell
   .\.venv\Scripts\Activate.ps1
   pip install -e ".[dev]"
   ```
   ```bash
   # macOS / Linux
   source .venv/bin/activate
   pip install -e ".[dev]"
   ```
   *(Alternatively, install runtime dependencies directly with `pip install -r requirements.txt`.)*

3. **Build the React frontend:**
   ```bash
   cd frontend
   npm install
   npm run build
   cd ..
   ```

4. **Configure environment variables:**
   Copy `.env.example` to `.env` and populate your provider keys (never commit `.env`):
   ```bash
   cp .env.example .env
   ```
   ```dotenv
   GEMINI_API_KEY=your_gemini_api_key
   GROQ_API_KEY=your_groq_api_key
   VISIOBENCH_DEFAULT_MODEL=gemini-3.5-flash-lite
   VISIOBENCH_DEFAULT_GROQ_MODEL=qwen/qwen3.8-27b
   ```
   > If no server key is configured in `.env`, the UI securely prompts for a session-only key stored in browser `sessionStorage`.

### Usage

Launch the integrated FastAPI backend and compiled React workbench:
```bash
python run.py
```
Open **`http://localhost:8000`** in your browser. From the landing view, sign in, create an isolated account, or enter **Guest Demo** mode to generate seeded chart batches, run single-provider or head-to-head comparisons, inspect failure traces, and export reports.

For containerized deployment, VISIOBench also provides a [`Dockerfile`](Dockerfile) and [`render.yaml`](render.yaml) blueprint that builds the frontend, pre-generates a 10-chart / 50-question starter batch (`seed=42`), and serves the application on port `8000`.

### Running Automated Tests

Execute the full Pytest suite from the repository root:
```bash
pytest -v
```

All **17 automated tests** validate:
- `tests/test_dataset_and_charts.py` - Seed determinism and headless Matplotlib PNG rendering across all 5 chart types and 3 complexity levels.
- `tests/test_questions_and_gt.py` - Balanced 5-category question synthesis and independent NumPy/Pandas ground-truth calculation.
- `tests/test_answer_checker.py` - Numeric unit/format normalization, calibrated tolerances, guarded label matching, and trend opposition safeguards.
- `tests/test_evaluator_and_metrics.py` - Missing key guards, mocked Gemini and Groq evaluation, per-chart grouped batching with fallback, rate-limit `retry-after` parsing, daily TPD fast-fail logic, and CSV/Markdown exports.
- `tests/test_auth.py` - SQLite user registration/login, HMAC token verification, workspace isolation, and workspace reset.
- `tests/test_api.py` - End-to-end FastAPI lifecycle across batch generation, evaluation polling, and exports.

---

## Core API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Runtime status, active provider configuration, and workspace totals |
| `POST` | `/api/auth/register` | Create user account and initialize isolated workspace |
| `POST` | `/api/auth/login` | Authenticate user and issue HMAC bearer session token |
| `GET` | `/api/overview` | Workspace summary, latest benchmark run, and sample specimen |
| `POST` | `/api/batches/generate` | Synthesize reproducible chart PNGs, datasets, and questions |
| `GET` | `/api/batches/{batch_id}/export` | Download ZIP bundle containing datasets, questions, and chart PNGs |
| `GET` | `/api/models?provider=gemini\|groq` | Retrieve preset and live-discovered vision models |
| `POST` | `/api/evaluations/run` | Launch async per-chart grouped evaluation (`gemini` or `groq`) |
| `GET` | `/api/evaluations/{run_id}` | Poll chart scan progress; returns metrics and rows once complete |
| `GET` | `/api/evaluations/{run_id}/export/{csv\|json\|report}` | Export evaluation results as CSV, JSON, or Markdown report |
| `POST` | `/api/workspace/reset` | Clear charts, dataset batches, and runs in the active workspace |

---

## Documentation Links

For deeper technical details, methodology specifications, and contribution guidelines, refer to the documentation included in this repository:

- [System Architecture Guide](ARCHITECTURE.md) - Deep dive into module architecture, data contracts, concurrency, retry/quota safeguards, and workspace isolation.
- [Contributing Guidelines](CONTRIBUTING.md) - Instructions for local environment setup, running the test suite and frontend build, and submitting pull requests.
- [Benchmark Methodology](docs/methodology.md) - Formal specification of dataset synthesis rules, question taxonomy, and tolerance scoring.
- [Technical Report](docs/technical_report.md) - Summary of system objectives, evaluation findings, and future scope.
- [Demo Walkthrough Script](docs/demo_script.md) - Step-by-step walkthrough for demonstrating VISIOBench features.

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

<div align="center">
  <b>Built by Shaurya, Neelavo, Farhan, and Badri</b> <br/>
  <i>Reproducible visual reasoning benchmarks for multimodal AI systems.</i>
</div>
