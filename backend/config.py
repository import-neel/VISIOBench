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

DEFAULT_MODEL = os.getenv("VISIOBENCH_DEFAULT_MODEL", "gemini-3.5-flash-lite")
DEFAULT_OPENAI_MODEL = os.getenv("VISIOBENCH_DEFAULT_OPENAI_MODEL", "gpt-4o-mini")

SUGGESTED_MODELS = [
    {
        "id": "gemini-3.5-flash-lite",
        "label": "Gemini 3.5 Flash-Lite",
        "description": "Fast, current-generation multimodal model (Recommended default)",
        "provider": "gemini",
    },
    {
        "id": "gemini-3.5-flash",
        "label": "Gemini 3.5 Flash",
        "description": "Balanced multimodal vision-reasoning model",
        "provider": "gemini",
    },
    {
        "id": "gemini-3.8-flash",
        "label": "Gemini 3.8 Flash",
        "description": "Higher-capability Flash tier for dense visual charts",
        "provider": "gemini",
    },
    {
        "id": "gemini-3.1-flash-lite",
        "label": "Gemini 3.1 Flash-Lite",
        "description": "Lightweight multimodal baseline for throughput comparisons",
        "provider": "gemini",
    },
]

SUGGESTED_OPENAI_MODELS = [
    {
        "id": "gpt-4o-mini",
        "label": "ChatGPT GPT-4o mini",
        "description": "Fast, cost-effective OpenAI Vision baseline",
        "provider": "openai",
    },
    {
        "id": "gpt-4o",
        "label": "ChatGPT GPT-4o",
        "description": "High-accuracy multimodal ChatGPT model",
        "provider": "openai",
    },
    {
        "id": "gpt-4.1-mini",
        "label": "ChatGPT GPT-4.1 mini",
        "description": "Compact OpenAI model for crisp chart extraction",
        "provider": "openai",
    },
    {
        "id": "gpt-4.1",
        "label": "ChatGPT GPT-4.1",
        "description": "Flagship OpenAI precision reasoning model",
        "provider": "openai",
    },
]
