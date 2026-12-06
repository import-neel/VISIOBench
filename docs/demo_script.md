# VISIOBENCH Demo Video Script (3:30 – 4:00)

**Recording Setup:**
- Start the server: `python run.py`
- Open `http://localhost:8000` at `1280x768` or `1440x900` (100% zoom).
- Ensure `.env` has `GEMINI_API_KEY` and/or `GROQ_API_KEY` configured (or prepare a session key).

---

## Segment 1 — Cover Specimen & Authentication (`0:00 – 0:40`)
- **Screen:** `http://localhost:8000/` (Landing Hero).
- **Actions:** Move the mouse around the dark canvas to highlight the interactive chart/math hover backdrop, tilt the central `"Visual Intelligence, Measured."` card, toggle between **Dark** and **Light** mode in the top bar, and click **Launch Benchmark** to show the Sign In / Create Account / Guest Demo modal.
- **Narration:**
  > "Multimodal models are increasingly trusted to read financial charts and telemetry dashboards, yet measuring true visual accuracy without dataset contamination or LLM self-grading bias is difficult. Meet VISIOBENCH—an automated visual reasoning benchmark platform built for Track 2."

## Segment 2 — Workbench Overview & Isolated Workspaces (`0:40 – 1:15`)
- **Actions:** Enter as Guest or create a fresh user account to show clean isolated records. Highlight the KPI cards, End-to-End Pipeline stages, and hover backdrop visible across every section.
- **Narration:**
  > "Each account starts with an isolated workspace and zero fabricated metrics. VISIOBENCH generates synthetic datasets, renders 160-DPI charts, computes exact Python ground truth, evaluates Gemini and Groq Vision models, and isolates failures."

## Segment 3 — Dataset Generation & Explorer (`1:15 – 2:00`)
- **Actions:**
  1. Open **Dataset Generation**, select all 5 chart types (`Bar`, `Line`, `Grouped Bar`, `Pie`, `Scatter`), pick complexity and seed, and click **Generate**.
  2. Inspect the generated chart PNG alongside its raw Pandas table and independent Python ground-truth computation traces.
  3. Open **Dataset Explorer** to filter specimens and show ZIP export.

## Segment 4 — Dual-Provider Evaluation: Gemini & Groq Vision (`2:00 – 3:00`)
- **Actions:**
  1. Open **Model Evaluation** and switch across **Google Gemini**, **Groq Vision** (`qwen/qwen3.8-27b`), and **Compare Both (Head-to-Head)**.
  2. Click **Compare** (`Request Delay: 0ms`). Point out how both models scan all charts first (`Charts X / Y`) cleanly without revealing partial row-by-row metrics, then publish complete accuracy, latency, and the full per-question ledger together when scanning completes.
- **Narration:**
  > "Instead of sending the same chart image over and over, VISIOBENCH batches questions per chart to cut token usage by ~4x, coordinates rate limits across Gemini and Groq, and holds results until every graph finishes scanning before revealing the full comparison."

## Segment 5 — Results, Exports & Failure Analysis (`3:00 – 3:45`)
- **Actions:**
  1. Open **Results** to inspect category and chart-type accuracy breakdowns plus CSV, JSON, and Markdown exports.
  2. Open **Failure Analysis** to inspect mismatched predictions paired directly with chart images and computation traces.
  3. Open **Methodology** briefly to conclude.
