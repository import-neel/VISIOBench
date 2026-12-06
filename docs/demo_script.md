# VISIOBENCH Demo Video Script (3:30 – 4:00)

**Recording Setup (Windows / OBS):**
- Start the server: `.\.venv\Scripts\python.exe run.py`
- Open `http://localhost:8000` in Chrome/Edge at `1440x900` (100% zoom, bookmarks bar hidden).
- Optional for live evaluation segment: have a valid `GEMINI_API_KEY` ready in `.env` or clipboard (if recording without a live key, follow the fallback note at `01:55`).

---

## Segment 1 — Hook & Landing Experience (`0:00 – 0:40`)
- **Screen:** `http://localhost:8000/` (Landing Hero cover).
- **Actions:** Move the mouse slowly across the central floating `"Visual Intelligence, Measured."` card to show the 3D perspective tilt, specular sheen, embedded grayscale chart specimen, and bottom live readiness strip.
- **Narration:**
  > "Vision-language models are increasingly trusted to read dashboards, financial reports, and scientific plots—but how do we actually measure whether an AI model perceives a chart accurately rather than guessing? Meet VISIOBENCH: an automated visual reasoning benchmark platform built for Track 2—Model Evaluation."

## Segment 2 — Problem & Workbench Overview (`0:40 – 1:10`)
- **Actions:** Click **Launch Benchmark** to transition smoothly into the **Overview** page. Point with cursor to the KPI strip (`10 Generated Charts`, `50 Generated Questions`, `Evaluated Questions`, `Latest Accuracy`) and the End-to-End Pipeline cards on the right.
- **Narration:**
  > "Inside the workbench, VISIOBENCH connects four deterministic stages: synthetic dataset and chart generation, independent ground-truth calculation in Python, multimodal evaluation through the Google Gen AI SDK, and automated failure diagnostics. Notice that until a real model run executes, VISIOBENCH shows an honest empty state—no fabricated metrics."

## Segment 3 — Reproducible Dataset & Chart Generation (`1:10 – 1:55`)
- **Actions:**
  1. Click **Dataset Generation** in the sidebar.
  2. Show the 5 chart type toggles (`Bar`, `Line`, `Grouped Bar`, `Pie`, `Scatter`), set Number of Charts to `5`, Complexity to `High`, Seed to `2026`, and click **Generate**.
  3. Click across 2–3 newly generated chart thumbnails (e.g., Grouped Bar and Scatter) and highlight the **Underlying Structured Dataset** table and **Independent Ground Truth** traces below.
- **Narration:**
  > "Let's generate a fresh reproducible benchmark batch with seed 2026 across all five chart types. VISIOBENCH builds structured NumPy and Pandas tables, renders 160-DPI Matplotlib charts, and synthesizes questions across five reasoning categories—maximum/minimum, value extraction, comparison, aggregation, and trend interpretation. Crucially, the ground truth and computation trace are calculated strictly in Python from the raw dataset—never by an AI model."

## Segment 4 — Dataset Explorer (`1:55 – 2:20`)
- **Actions:** Click **Dataset Explorer**, filter by `pie` and `line`, type a search term, and show a full chart PNG next to its structured table and ground-truth derivation.
- **Narration:**
  > "In the Dataset Explorer, researchers can audit any chart image alongside its exact tabular records and verifiable expected answers—and export the entire bundle as a reproducible ZIP archive."

## Segment 5 — Live Gemini Vision Evaluation (`2:20 – 3:05`)
- **Actions:**
  1. Click **Model Evaluation** in the sidebar.
  2. Point out the API Key status panel (`GEMINI_API_KEY` via `.env` or secure session key input).
  3. Select the batch, select `gemini-3.5-flash-lite`, set Max Questions to `10` (for quick live demo), and click **Run Benchmark**.
  4. Wait a few seconds as the live progress bar and per-question latency table populate.
  *(Fallback if offline/without key during recording: explain the missing-key guard and show how session keys or `.env` configuration work, or trigger a quick test run if key is loaded.)*
- **Narration:**
  > "Next, on the Model Evaluation page, VISIOBENCH sends only the chart PNG image and question text to Gemini—strictly withholding the underlying dataset. As responses return, we track per-question latency and evaluate answers with tolerance-aware numerical normalization and guarded label matching. Any API errors are tracked separately so transport failures never distort reasoning accuracy."

## Segment 6 — Results & Failure Analysis (`3:05 – 3:45`)
- **Actions:**
  1. Click **Results** to show Overall Accuracy, Category Accuracy bars, Chart-Type Accuracy bars, Latency stats, and CSV/JSON/Markdown export buttons.
  2. Click **Failure Analysis** to inspect an incorrect answer card showing the chart image, expected ground truth, AI parsed answer, full raw model response, and mismatch diagnosis.
  3. Briefly click **Methodology** to show the documented benchmark specification.
- **Narration:**
  > "In Results, we break performance down by reasoning category and chart modality, with one-click CSV, JSON, and Markdown report exports. And in Failure Analysis, every wrong answer is paired directly with its chart image, ground-truth trace, and raw model output so engineers can pinpoint whether errors came from reading bar heights, arithmetic, or trend misinterpretation. That is VISIOBENCH—visual intelligence, measured."
