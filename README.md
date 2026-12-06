# VISIOBENCH

### Automated Visual Reasoning Benchmark for AI Models

**Track 2 — Visual Problem & Model Evaluation**

VISIOBENCH is a reproducible, end-to-end automated benchmark platform that evaluates how accurately vision-capable AI models read, ground, and reason about quantitative charts. Instead of relying on static datasets or using an LLM to grade itself, VISIOBENCH generates structured synthetic datasets, renders crisp Matplotlib chart images, derives verifiable reasoning questions across five categories, independently computes exact ground truth in Python, evaluates vision models strictly on chart images via the official Google Gen AI SDK, and surfaces granular failure diagnostics.

---

## Problem Statement

Multimodal AI systems are increasingly tasked with reading financial reports, telemetry dashboards, and scientific figures. Yet evaluating chart understanding rigorously is difficult:
- Static public benchmarks risk training-data contamination.
- LLM-as-a-judge pipelines introduce circular bias when ground truth is not deterministically verified.
- Aggregate accuracy alone hides whether a model failed due to visual perception errors, arithmetic mistakes, trend reversal, or transient API failures.

## Solution Overview

VISIOBENCH implements a seven-stage reproducible evaluation loop:
1. **Synthetic Dataset Engine** (`backend/dataset_generator.py`) — Generates deterministic, seed-controlled datasets using NumPy and Pandas across **Bar**, **Line**, **Grouped Bar**, **Pie**, and **Scatter** modalities and **Low / Medium / High** complexity tiers.
2. **Chart Image Renderer** (`backend/chart_generator.py`) — Renders crisp 160 DPI Matplotlib PNG charts paired with unique chart IDs and structured data bindings.
3. **Question Synthesizer** (`backend/question_generator.py`) — Automatically creates unambiguous, answerable questions across **Maximum/Minimum**, **Value Extraction**, **Comparison**, **Aggregation**, and **Trend Interpretation**.
4. **Independent Ground-Truth Calculator** (`backend/ground_truth.py`) — Computes canonical answers and step-by-step computation traces directly from the structured Pandas/NumPy data—never via an AI model.
5. **Multimodal AI Evaluator** (`backend/model_evaluator.py`) — Sends only the chart PNG image and question text to Google Gemini (`google-genai`) and Groq Vision (`httpx` REST client), recording wall-clock latency and full raw responses.
6. **Metrics & Error Separation** (`backend/metrics.py`) — Computes overall accuracy, per-category accuracy, per-chart-type accuracy, and min/avg/max latency while strictly excluding API/transport errors from reasoning accuracy.
7. **Failure Diagnostics & Editorial Workbench** (`frontend/`) — Dark monochromatic editorial UI modeled after a minimalist research studio, complete with exportable CSV, JSON, Markdown reports, and ZIP dataset bundles.

---

## Architecture

```text
VISIOBENCH/
├── backend/
│   ├── api.py                 # FastAPI REST API + SPA static host
│   ├── config.py              # Paths, supported chart types, model presets
│   ├── models.py              # Pydantic schemas
│   ├── dataset_generator.py   # Seeded NumPy/Pandas dataset generator
│   ├── chart_generator.py     # Matplotlib 160 DPI PNG renderer
│   ├── question_generator.py  # 5-category verifiable question generator
│   ├── ground_truth.py        # Independent Python ground-truth calculator
│   ├── answer_checker.py      # Numerical tolerance & guarded text matching
│   ├── model_evaluator.py     # Official Google Gen AI SDK vision evaluator
│   ├── metrics.py             # Accuracy, latency & failure pattern analytics
│   ├── pipeline.py            # Batch orchestration
│   └── storage.py             # JSON/CSV/Markdown/ZIP persistence & exports
├── frontend/                  # React + TypeScript + Vite + Tailwind CSS UI
├── data/                      # Local generated charts, datasets & questions
├── results/                   # Persisted benchmark evaluation runs
├── tests/                     # Automated pytest suite
├── docs/                      # Methodology, Technical Report & Demo Script
├── assets/                    # Design reference recording
├── Dockerfile                 # Single-container production build
├── render.yaml                # Render deployment blueprint
└── run.py                     # Unified production server launcher
```

## Technology Stack

- **Backend & Core Logic:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, NumPy, Pandas, Matplotlib, Pillow
- **AI Integration:** Official Google Gen AI SDK (`google-genai`) + Groq Vision REST API (`httpx`)
- **Frontend:** React 18, TypeScript, Vite 6, Tailwind CSS v4, Lucide Icons
- **Testing & Deployment:** Pytest, Docker, Render Blueprint (`render.yaml`)

---

## Installation & Running Locally

### Prerequisites
- Python 3.11+ (`python --version`)
- Node.js 18+ (`node --version`)
- A Google Gemini API key from Google AI Studio (required for live model evaluation)

### 1. Clone and set up the Python environment
```bash
git clone https://github.com/<your-username>/visiobench.git
cd visiobench
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Build the frontend
```bash
cd frontend
npm install
npm run build
cd ..
```

### 3. Configure your API keys
Copy `.env.example` to `.env` and add your Gemini and/or Groq API key:
```bash
cp .env.example .env
# Edit .env and set:
# GEMINI_API_KEY=your_gemini_key_here
# GROQ_API_KEY=your_groq_key_here
```
> Alternatively, you can leave `.env` empty and enter a temporary session-only key directly in the **Model Evaluation** page inside the web UI (held in memory per request, never saved to disk).

### 4. Start VISIOBENCH
```bash
python run.py
```
Open **`http://localhost:8000`** in your browser.

*(For frontend hot-reload during development, run `uvicorn backend.api:app --reload --port 8000` in one terminal and `cd frontend && npm run dev` in another.)*

---

## Generating Datasets & Running Evaluations

1. **Generate Datasets:** Open **Dataset Generation**, select chart types (`bar`, `line`, `grouped_bar`, `pie`, `scatter`), number of charts, complexity (`low`, `medium`, `high`), and a random seed, then click **Generate**. Charts PNGs are saved under `data/generated_charts/`, datasets under `data/datasets/`, and verifiable questions under `data/questions/`.
2. **Inspect Ground Truth:** Open **Dataset Explorer** to inspect each PNG alongside its structured table and deterministic Python computation traces.
3. **Run AI Evaluation:** Open **Model Evaluation**, select **Google Gemini**, **Groq Vision** (`qwen/qwen3.8-27b`), or **Compare Both (Head-to-Head)**, pick a dataset batch and model, and click **Run Benchmark**.
4. **Interpret Results & Failures:**
   - **Accuracy** = `Correct / (Correct + Incorrect)`. API errors and empty responses are reported separately and never counted as incorrect reasoning answers.
   - **Failure Analysis** displays every mismatched chart image, expected ground truth, parsed answer, full raw response, and mismatch diagnosis.
   - Export full runs as **CSV**, **JSON**, or **Markdown Summary Reports**.

---

## Running Automated Tests

```bash
pytest -v
```
Tests verify dataset reproducibility, Matplotlib PNG generation across all 5 chart types, 5-category question coverage, independent Pandas/NumPy ground-truth verification, numerical tolerance & guarded label matching, API error separation, missing API key handling, exports, and end-to-end FastAPI routes.

---

## Deployment

VISIOBENCH ships with a production `Dockerfile` and `render.yaml` blueprint that builds the React frontend, pre-generates an initial 10-chart / 50-question reproducible dataset (`seed=42`), and serves both API and UI from a single Uvicorn service on port `8000`.

- **Live Deployment URL:** *Pending deployment authorization (see deployment section in final report)*

---

## Limitations & Future Improvements

- **Current Scope:** Evaluates clean synthetic quantitative charts rather than scanned/noisy real-world document screenshots.
- **Single-Turn Zero-Shot Protocol:** Measures direct visual chart perception rather than multi-step code-execution tool use.
- **Future Work:** Multi-model head-to-head comparison leaderboards, stacked bar / multi-line / dual-axis chart families, noisy/perturbed visual stress tests, and async concurrent evaluation queues.

## License

MIT License — see [LICENSE](LICENSE).
