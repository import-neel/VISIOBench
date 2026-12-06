"""Central configuration and filesystem paths for VISIOBENCH."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DATA_DIR = PROJECT_ROOT / "data"
CHARTS_DIR = DATA_DIR / "generated_charts"
DATASETS_DIR = DATA_DIR / "datasets"
QUESTIONS_DIR = DATA_DIR / "questions"
RESULTS_DIR = PROJECT_ROOT / "results"
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"

for _directory in (CHARTS_DIR, DATASETS_DIR, QUESTIONS_DIR, RESULTS_DIR):
    _directory.mkdir(parents=True, exist_ok=True)

SUPPORTED_CHART_TYPES = ("bar", "line", "grouped_bar", "pie", "scatter")
SUPPORTED_COMPLEXITIES = ("low", "medium", "high")
QUESTION_CATEGORIES = (
    "max_min",
    "value_extraction",
    "comparison",
    "aggregation",
    "trend_interpretation",
)

DEFAULT_MODEL = os.getenv("VISIOBENCH_DEFAULT_MODEL", "gemini-2.5-flash")

SUGGESTED_MODELS = [
    {
        "id": "gemini-2.5-flash",
        "label": "Gemini 2.5 Flash",
        "description": "Fast, balanced multimodal reasoning model (Recommended default)",
    },
    {
        "id": "gemini-2.5-pro",
        "label": "Gemini 2.5 Pro",
        "description": "High-capability reasoning model for dense visual charts",
    },
    {
        "id": "gemini-2.0-flash",
        "label": "Gemini 2.0 Flash",
        "description": "Low-latency baseline vision-language model",
    },
    {
        "id": "gemini-2.5-flash-lite",
        "label": "Gemini 2.5 Flash-Lite",
        "description": "Ultra-fast lightweight model for throughput comparisons",
    },
]
