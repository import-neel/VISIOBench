# VISIOBENCH

### Automated Visual Reasoning Benchmark Platform for Multimodal AI Models

[![Python 3.12](https://img.shields.io/badge/Python-3.12-blue.svg)](#technology-stack)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](#architecture)
[![React 18](https://img.shields.io/badge/Frontend-React%2018%20%2B%20TypeScript-61DAFB.svg)](#architecture)
[![Providers](https://img.shields.io/badge/Providers-Google%20Gemini%20%7C%20Groq%20Vision-a3e635.svg)](#multimodal-providers)
[![Tests](https://img.shields.io/badge/Pytest-17%2F17%20Passing-22c55e.svg)](#running-automated-tests)
[![License: MIT](https://img.shields.io/badge/License-MIT-lightgrey.svg)](LICENSE)

**Hackathon Track 2 — Visual Problem & Model Evaluation**
**Repository:** [https://github.com/import-neel/VISIOBench](https://github.com/import-neel/VISIOBench)
**Built by:** Abdeali, Farhan, Neelavo, Shaurya

VISIOBENCH is a reproducible, end-to-end automated benchmark platform that evaluates how accurately vision-capable AI models read, ground, and quantitatively reason over charts. Rather than trusting static public benchmarks (subject to memorization) or LLM-as-a-judge pipelines, VISIOBENCH procedurally generates seeded datasets, renders publication-grade Matplotlib chart images, synthesizes multi-category questions, computes exact ground truth deterministically in Python, evaluates **Google Gemini** and **Groq Vision** strictly on chart PNGs, and diagnoses failure modes with zero score fabrication.

---

## Problem Statement

Multimodal AI systems are increasingly deployed to interpret financial charts, operational telemetry, and scientific plots, yet rigorously evaluating chart comprehension remains difficult:
- **Benchmark Contamination:** Static web datasets leak into pretraining corpora.
- **Circular Grading:** Using another LLM to verify chart answers introduces silent grading errors.
- **Opaque Failures:** Single aggregate accuracy scores obscure whether errors stem from perception misreads, arithmetic mistakes, trend reversals, or API rate limits.
- **Latency & Token Waste:** Querying each question individually against vision models sends redundant image tokens and hits free-tier RPM/TPM limits prematurely.

---

## Core Capabilities

| Capability | Implementation |
|---|---|
| **Seeded Synthetic Data** | Deterministic NumPy/Pandas generator across **Bar**, **Line**, **Grouped Bar**, **Pie**, and **Scatter** charts at **Low / Medium / High** complexity tiers with strict tie-prevention constraints. |
| **Chart Rendering** | Headless 160-DPI Matplotlib (`Agg`) renderer producing clean PNG charts in **Publication Light** and **Editorial Dark** styles with collision-free labels. |
| **5-Category Question Engine** | Synthesizes unambiguous queries across `max_min`, `value_extraction`, `comparison`, `aggregation`, and `trend_interpretation`. |
| **Deterministic Ground Truth** | Computes canonical answers, numerical/label tolerances, aliases, and step-by-step computation traces purely from structured data in Python. |
| **Dual Multimodal Providers** | Evaluates **Google Gemini** (`google-genai` SDK) and **Groq Vision** (`qwen/qwen3.8-27b` over `httpx`) independently or in **Compare Both (Head-to-Head)** mode on identical batches. |
| **Per-Chart Grouped Batching** | Sends all questions for a chart together in one structured JSON call (`~4x` fewer image tokens and API requests), with automatic single-question fallback if any question is omitted. |
| **Held-Until-Complete Reporting** | Progress updates track chart scanning (`charts_completed / charts_total`), while accuracy, latency, and per-question results reveal together only once every chart finishes scanning. |
| **Rate-Limit & Quota Guard** | Auto-retries Gemini 15-RPM (`Please retry in Xs`) and Groq per-minute (`retry-after`) limits while failing fast on exhausted daily TPD caps, zero-credit responses, or invalid API keys (`api_error` excluded from reasoning accuracy). |
| **User Accounts & Isolation** | SQLite-backed sign-up/sign-in (`PBKDF2-HMAC-SHA256` + HMAC bearer sessions) with isolated per-user chart/dataset/run workspaces, Guest Demo mode, and one-click Workspace Reset. |
| **Editorial Research UI** | Monochromatic Dark/Light studio interface with an interactive chart/math hover backdrop across the landing hero and every workbench section, plus CSV, JSON, Markdown report, and ZIP exports. |

---

## Evaluation Pipeline Architecture

```mermaid
flowchart LR
    A["Seeded Dataset Engine<br/>(NumPy / Pandas)"] --> B["160-DPI PNG Renderer<br/>(Matplotlib Agg)"]
    A --> C["5-Category Question<br/>Synthesizer"]
    A --> D["Independent Ground Truth<br/>(Exact Value + Trace)"]
    B --> E["Visual-Only Grouped Prompting<br/>(Gemini SDK & Groq Vision)"]
    C --> E
    E --> F["Tolerance & Guarded<br/>Answer Checker"]
    D --> F
    F --> G["Held-Until-Complete Metrics,<br/>Head-to-Head Diff & Exports"]
```

---

## Project Structure

```text
VISIOBench/
├── backend/
│   ├── __init__.py
│   ├── api.py                   FastAPI server, workspace auth routing & SPA static host
│   ├── auth.py                  SQLite user store, PBKDF2 passwords & HMAC session tokens
│   ├── config.py                Environment configuration, paths & Gemini/Groq presets
│   ├── models.py                Pydantic v2 schemas for datasets, runs & metrics
│   ├── dataset_generator.py     Deterministic NumPy/Pandas dataset synthesizer
│   ├── chart_generator.py       Headless 160-DPI Matplotlib PNG chart renderer
│   ├── question_generator.py    5-category verifiable question builder with tie guards
│   ├── ground_truth.py          Independent Python ground-truth calculator & tracer
│   ├── answer_checker.py        Tolerance-aware numeric, guarded label & trend scorer
│   ├── model_evaluator.py       Gemini & Groq multimodal clients, chart batching & retries
│   ├── metrics.py               Accuracy, latency, breakdown & failure pattern analytics
│   ├── pipeline.py              End-to-end batch generation orchestrator
│   └── storage.py               Workspace persistence & CSV/JSON/Markdown/ZIP exporters
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── src/
│       ├── App.tsx
│       ├── main.tsx
│       ├── index.css            Editorial Dark & Light themes
│       ├── api/client.ts        Typed REST client with session & provider headers
│       ├── types/index.ts       Shared TypeScript models
│       ├── components/
│       │   ├── AuthModal.tsx
│       │   ├── InteractiveChartBackdrop.tsx
│       │   ├── LandingHero.tsx
│       │   ├── MetricBar.tsx
│       │   ├── SidebarNav.tsx
│       │   ├── StatusBadge.tsx
│       │   └── ThemeToggle.tsx
│       └── pages/
│           ├── OverviewPage.tsx
│           ├── DatasetGenerationPage.tsx
│           ├── ModelEvaluationPage.tsx
│           ├── ResultsPage.tsx
│           ├── FailureAnalysisPage.tsx
│           ├── DatasetExplorerPage.tsx
│           └── MethodologyPage.tsx
├── tests/
│   ├── test_answer_checker.py
│   ├── test_api.py
│   ├── test_auth.py
│   ├── test_dataset_and_charts.py
│   ├── test_evaluator_and_metrics.py
│   └── test_questions_and_gt.py
├── docs/
│   ├── demo_script.md
│   ├── methodology.md
│   └── technical_report.md
├── data/
│   ├── datasets/.gitkeep
│   ├── generated_charts/.gitkeep
│   └── questions/.gitkeep
├── results/
│   └── .gitkeep
├── .env.example
├── .gitignore
├── Dockerfile
├── LICENSE
├── render.yaml
├── requirements.txt
└── run.py
```

---

## Technology Stack

- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, NumPy, Pandas, Matplotlib, Pillow, SQLite
- **Multimodal Inference:** Google Gen AI SDK (`google-genai`) & Groq Vision REST API (`httpx`)
- **Frontend:** React 18, TypeScript, Vite 6, Tailwind CSS v4, Lucide Icons
- **Testing & Deployment:** Pytest, Docker, Render Blueprint (`render.yaml`)

---

## Quickstart (Local Setup)

### Prerequisites
- Python `3.11+`
- Node.js `18+`
- API key(s) for **Google Gemini** (`GEMINI_API_KEY`) and/or **Groq** (`GROQ_API_KEY`)

### 1. Clone and set up the Python environment
```bash
git clone https://github.com/import-neel/VISIOBench.git
cd VISIOBench
python -m venv .venv
```

Activate the virtual environment and install dependencies:
```powershell
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
```bash
# macOS / Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Build the React frontend
```bash
cd frontend
npm install
npm run build
cd ..
```

### 3. Configure environment variables
Copy `.env.example` to `.env` and set your keys (never commit `.env`):
```bash
cp .env.example .env
```
```dotenv
GEMINI_API_KEY=your_gemini_api_key
GROQ_API_KEY=your_groq_api_key
VISIOBENCH_DEFAULT_MODEL=gemini-3.5-flash-lite
VISIOBENCH_DEFAULT_GROQ_MODEL=qwen/qwen3.8-27b
```
> If no server key is configured in `.env`, the UI prompts securely for a session-only key held in browser `sessionStorage`.

### 4. Launch VISIOBENCH
```bash
python run.py
```
Open **`http://localhost:8000`** in your browser.

---

## Running Automated Tests

```bash
pytest -v
```

All **17 automated tests** verify:
- Seed-controlled dataset determinism and Matplotlib PNG rendering across all 5 chart families and 3 complexity levels (`test_dataset_and_charts.py`)
- Balanced 5-category question coverage and independent Python ground-truth accuracy (`test_questions_and_gt.py`)
- Numerical tolerance checking, guarded label matching, and trend opposition safeguards (`test_answer_checker.py`)
- Missing key guards, mocked Groq & Gemini evaluation, per-chart grouped batching with fallback, rate-limit `retry-after` parsing, daily TPD fast-fail, and metric/export generation (`test_evaluator_and_metrics.py`)
- Authentication lifecycle and workspace isolation/reset (`test_auth.py`)
- End-to-end FastAPI API endpoints (`test_api.py`)

---

## Core API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Runtime configuration, active provider status & workspace totals |
| `POST` | `/api/auth/register` | Create user account and isolated workspace |
| `POST` | `/api/auth/login` | Authenticate user and issue session token |
| `POST` | `/api/batches/generate` | Synthesize reproducible chart PNGs, datasets & questions |
| `GET` | `/api/models?provider=gemini\|groq` | Return preset & live-discovered vision models |
| `POST` | `/api/evaluations/run` | Start async per-chart grouped evaluation (`gemini` or `groq`) |
| `GET` | `/api/evaluations/{run_id}` | Poll scan progress; returns metrics & results once all charts complete |
| `GET` | `/api/evaluations/{run_id}/export/{csv\|json\|report}` | Export structured evaluation results or Markdown summary |
| `POST` | `/api/workspace/reset` | Clear charts, batches & runs in the active workspace |

---

## Deployment

VISIOBENCH includes a production [`Dockerfile`](Dockerfile) and [`render.yaml`](render.yaml) blueprint that compiles the frontend, pre-generates an initial 10-chart / 50-question reproducible dataset (`seed=42`), and serves both API and SPA from a single Uvicorn server on port `8000`.

---

## Documentation

- [Technical Report](docs/technical_report.md)
- [Benchmark Methodology](docs/methodology.md)
- [Demo Walkthrough Script](docs/demo_script.md)

---

## License

MIT License — see [LICENSE](LICENSE).
