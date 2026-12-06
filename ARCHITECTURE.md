# VISIOBench System Architecture

This document details the internal system design, data contracts, multimodal evaluation orchestration, answer-checking safeguards, and workspace isolation architecture of **VISIOBench**.

---

## 1. Architectural Overview

VISIOBench is organized as a modular Python backend (`backend/`) paired with a compiled React + TypeScript Single Page Application (`frontend/`), served jointly by FastAPI and Uvicorn via `run.py`.

Every benchmark unit links four immutable artifacts:

```text
(DatasetRecord, ChartPNG, QuestionItem, GroundTruthRecord)
```

No vision-language model ever inspects raw tabular records or ground-truth payloads during evaluation; models receive only rendered 160-DPI chart PNGs and natural-language question prompts.

```mermaid
flowchart LR
    Client["React SPA (frontend/src)"] -->|REST + Bearer Token + Provider Key Header| API["FastAPI Server (backend/api.py)"]
    API -->|Auth & Token Verification| Auth["SQLite + HMAC Auth (backend/auth.py)"]
    API -->|Resolve Paths| Storage["Workspace Storage (backend/storage.py)"]
    API -->|Generate Batch| Pipeline["Generation Pipeline (backend/pipeline.py)"]
    Pipeline --> DataGen["Dataset Generator (NumPy / Pandas)"]
    Pipeline --> ChartGen["Chart Renderer (Matplotlib Agg)"]
    Pipeline --> QGen["Question Generator"]
    Pipeline --> GT["Ground Truth Calculator"]
    API -->|Background Task| Eval["Model Evaluator (backend/model_evaluator.py)"]
    Eval --> Gemini["Google Gen AI SDK"]
    Eval --> Groq["Groq Vision REST API (httpx)"]
    Eval --> Checker["Answer Checker (backend/answer_checker.py)"]
    Eval --> Metrics["Metrics & Failure Analytics (backend/metrics.py)"]
```

---

## 2. Backend Module Architecture

| Module | Responsibility |
|---|---|
| `backend/config.py` | Loads `.env`, resolves `data/` and `results/` paths, defines chart types, complexity levels, and suggested Gemini/Groq model presets. |
| `backend/models.py` | Pydantic v2 schemas (`DatasetRecord`, `QuestionItem`, `GroundTruthRecord`, `DatasetBatch`, `EvaluationConfig`, `QuestionEvaluationResult`, `BenchmarkMetrics`, `BenchmarkRun`). |
| `backend/dataset_generator.py` | Generates seeded tabular datasets using `numpy.random.default_rng(seed)` across `bar`, `line`, `grouped_bar`, `pie`, and `scatter` charts. |
| `backend/chart_generator.py` | Headless Matplotlib (`Agg`) renderer producing `8.4 x 5.2 in` charts at `160 DPI` in `publication_light` or `editorial_dark` themes. |
| `backend/question_generator.py` | Emits unambiguous questions across `max_min`, `value_extraction`, `comparison`, `aggregation`, and `trend_interpretation`. |
| `backend/ground_truth.py` | Computes canonical answers, absolute/relative tolerances, acceptable aliases, and explicit `computation_trace` strings strictly in Python. |
| `backend/answer_checker.py` | Extracts `ANSWER:` conclusions, normalizes numeric/text formats, guards against multi-number/multi-label ambiguity, and classifies failure modes. |
| `backend/model_evaluator.py` | Implements `GroqClient`, Google Gen AI SDK wrappers, per-chart grouped JSON prompting (`evaluate_chart_group`), single-question fallback, and 429/quota handling. |
| `backend/metrics.py` | Aggregates overall accuracy, category/chart/complexity breakdowns, latency statistics, and six-class failure patterns while excluding API errors from accuracy. |
| `backend/pipeline.py` | Orchestrates deterministic batch generation (`generate_benchmark_batch`) and persists dataset/question artifacts. |
| `backend/auth.py` | Manages SQLite user accounts (`visiobench_users.db`), `PBKDF2-HMAC-SHA256` password hashing (`200,000` iterations), and HMAC-SHA256 bearer session tokens (`7-day` TTL). |
| `backend/storage.py` | Maps guest vs authenticated users to isolated `WorkspacePaths` and exports CSV, JSON, Markdown reports, and ZIP bundles. |
| `backend/api.py` | Exposes REST endpoints, manages background evaluation runs (`_ACTIVE_RUNS` with `_RUNS_LOCK`), and serves the compiled frontend from `frontend/dist/`. |

---

## 3. Data Synthesis & Ground-Truth Independence

### Deterministic Seeding and Tie Prevention
`generate_benchmark_batch` derives per-chart seeds as `chart_seed = seed + idx * 1009` and per-chart question seeds as `chart_seed + 77`. Inside `backend/dataset_generator.py`, uniqueness helpers (`_unique_values`, `_ensure_unique_step_increases`) prevent ambiguous extrema (`max`, `min`) or tied consecutive line increases.

### Calibration of Ground-Truth Tolerances
`compute_ground_truth` sets tolerances directly from operation type and chart complexity:
- **`value_at`**: `tolerance = 0.25` (high complexity) or `0.5` (low/medium), `relative_tolerance = 0.015`.
- **`abs_diff`**: `tolerance = max(base_tol, 0.5)`, `relative_tolerance = 0.02`.
- **`sum_selected`, `mean_series`, `range_span`**: `tolerance = 0.6`, `relative_tolerance = 0.02`.
- **`sum_series`**: `tolerance = max(1.0, 0.02 * |total|)`, `relative_tolerance = 0.02`.

---

## 4. Multimodal Evaluation Lifecycle

```mermaid
sequenceDiagram
    participant UI as Frontend / Client
    participant API as FastAPI Server
    participant BG as Background Runner
    participant LLM as Gemini / Groq Vision
    participant Store as Workspace Storage

    UI->>API: POST /api/evaluations/run (batch_id, provider, model_name)
    API->>API: Resolve workspace & provider API key
    API->>BG: Schedule _execute_evaluation_run(run_id)
    API-->>UI: 200 OK { run_id, status: "running" }

    loop Each chart_id group
        BG->>LLM: evaluate_chart_group(160-DPI PNG + numbered questions, JSON mode)
        alt All question indices returned
            LLM-->>BG: JSON answers array
        else Missing index or invalid JSON
            BG->>LLM: evaluate_single_question fallback per missing item
            LLM-->>BG: ANSWER / REASONING lines
        end
        BG->>BG: Update charts_completed & completed_questions only
        UI->>API: GET /api/evaluations/{run_id}
        API-->>UI: status="running", progress counters (results held)
    end

    BG->>BG: compute_metrics(results) & sort by question order
    BG->>Store: save_run(run_obj)
    UI->>API: GET /api/evaluations/{run_id}
    API-->>UI: status="completed" / "completed_with_errors", full results & metrics
```

### Key Execution Invariants
1. **Per-Chart Grouped Prompting**: `group_questions_by_chart` batches all selected questions referencing the same chart PNG into one JSON-mode call, keeping visual resolution intact while eliminating repeated image uploads.
2. **Provider-Specific Concurrency**:
   - **Google Gemini**: Executes chart groups concurrently with `ThreadPoolExecutor(max_workers=min(3, len(groups)))` when `request_delay_ms == 0`.
   - **Groq Vision**: Executes chart groups sequentially to respect strict per-minute token caps (`ITPM`) and sets `reasoning_effort = "none"` for `qwen` models to avoid verbose thinking truncation.
3. **Held-Until-Complete Reporting**: During `status == "running"`, `_execute_evaluation_run` updates only `charts_completed` and `completed_questions`. Full `results` and `metrics` are populated and persisted atomically once scanning completes across all charts.
4. **Transient Retries vs. Fatal Fast-Fail**: `_is_fatal_provider_error` distinguishes transient `429`/`503` limits (retried using `retry-after`, `x-ratelimit-reset-*`, or body duration hints up to `75s`) from daily quota exhaustion (`TPD`/`RPD`), `x-should-retry: false`, zero-credit errors, and `401` auth errors, which terminate remaining chart groups cleanly and mark unscanned questions as `unevaluated`.

---

## 5. Multi-User Authentication & Workspace Isolation

```mermaid
flowchart TD
    Req["Incoming HTTP Request"] --> Check{"Bearer Token Present & Valid?"}
    Check -->|"No / Guest Mode"| Guest["Guest Workspace: data/ & results/"]
    Check -->|"Yes (HMAC-SHA256 Verified)"| User["Isolated Workspace: data/workspaces/user_<id>/"]

    User --> U1["generated_charts/"]
    User --> U2["datasets/"]
    User --> U3["questions/"]
    User --> U4["results/"]
```

- Passwords are salted and hashed with `PBKDF2-HMAC-SHA256` (`200,000` iterations).
- Session tokens encode `sub`, `name`, `email`, and `exp` in URL-safe Base64 signed with HMAC-SHA256 using `VISIOBENCH_AUTH_SECRET` (or an auto-generated `.auth_secret` key in `data/`).
- `POST /api/workspace/reset` clears active in-memory runs and deletes generated PNGs, JSON batches, CSV summaries, and evaluation runs strictly within the caller's resolved `WorkspacePaths`.

---

## 6. Frontend Workbench Architecture

The React 18 + TypeScript interface (`frontend/src/`) connects to the backend through a typed REST client (`frontend/src/api/client.ts`) that attaches the bearer session token and optional `X-Gemini-Api-Key` / `X-Groq-Api-Key` session headers:

- **`LandingHero.tsx` & `AuthModal.tsx`**: Interactive specimen card, Dark/Light theme toggle, and Sign In / Register / Guest Demo flow.
- **Workbench Views (`frontend/src/pages/`)**:
  1. `OverviewPage.tsx` - Workspace KPI totals, recent evaluation ledger, and pipeline summary.
  2. `DatasetGenerationPage.tsx` - Configurable seed, chart type selection, complexity tier, and light/dark chart rendering.
  3. `ModelEvaluationPage.tsx` - Provider switcher (Google Gemini, Groq Vision, and Head-to-Head Compare Both), model discovery, live scan progress, and comparison diffs.
  4. `ResultsPage.tsx` - Category, chart-type, and complexity accuracy breakdowns with CSV, JSON, and Markdown exports.
  5. `FailureAnalysisPage.tsx` - Chart-paired inspection of incorrect answers, `mismatch_reason`, `failure_type`, and `computation_trace`.
  6. `DatasetExplorerPage.tsx` - Specimen browser with tabular ground-truth inspection and batch ZIP download.
  7. `MethodologyPage.tsx` - Embedded benchmark specification and scoring transparency view.

---

<div align="center">
  <b>Built by Shaurya, Neelavo, Farhan, and Badri</b>
</div>
