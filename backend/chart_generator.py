"""Matplotlib chart image renderer for VISIOBENCH synthetic datasets."""

from __future__ import annotations

from pathlib import Path
from typing import Literal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from backend.config import CHARTS_DIR
from backend.models import DatasetRecord

ChartTheme = Literal["publication_light", "editorial_dark"]

_LIGHT_PALETTE = ["#18181B", "#52525B", "#A1A1AA", "#3F3F46", "#71717A", "#27272A", "#D4D4D8", "#09090B"]
_DARK_PALETTE = ["#F5F5F5", "#A3E635", "#A0A0A0", "#737373", "#D4D4D8", "#525252", "#E4E4E7", "#404040"]


def _format_num(val: float, complexity: str) -> str:
    if complexity == "high" or (abs(val - round(val)) > 1e-6):
        return f"{val:.1f}"
    return f"{int(round(val))}"


def render_chart_image(
    dataset: DatasetRecord,
    output_dir: Path = CHARTS_DIR,
    theme: ChartTheme = "publication_light",
) -> Path:
    """Render a DatasetRecord to a crisp PNG chart and return its output path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{dataset.chart_id}.png"

    is_dark = theme == "editorial_dark"
    bg_color = "#111111" if is_dark else "#FFFFFF"
    fg_color = "#F5F5F5" if is_dark else "#111111"
    muted_color = "#A0A0A0" if is_dark else "#52525B"
    grid_color = "#262626" if is_dark else "#E4E4E7"
    accent_color = "#A3E635" if is_dark else "#18181B"
    palette = _DARK_PALETTE if is_dark else _LIGHT_PALETTE

    fig, ax = plt.subplots(figsize=(8.4, 5.2), dpi=160)
    fig.patch.set_facecolor(bg_color)
    ax.set_facecolor(bg_color)

    ctype = dataset.chart_type
    x_labels = [str(x) for x in dataset.x_values]

    if ctype == "bar":
        vals = dataset.series[0].values
        x_pos = np.arange(len(x_labels))
        bars = ax.bar(x_pos, vals, width=0.58, color=accent_color, edgecolor=fg_color, linewidth=0.6, zorder=3)
        max_v = max(vals)
        ax.set_ylim(0, max_v * 1.22)
        ax.set_xticks(x_pos)
        rot = 25 if len(x_labels) > 6 else 0
        ax.set_xticklabels(x_labels, rotation=rot, ha="right" if rot else "center", fontsize=9.5, color=fg_color)
        for bar, v in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                v + max_v * 0.025,
                _format_num(v, dataset.complexity),
                ha="center",
                va="bottom",
                fontsize=8.5,
                fontweight="bold",
                color=fg_color,
            )
        ax.yaxis.grid(True, linestyle="--", alpha=0.8, color=grid_color, zorder=0)

    elif ctype == "grouped_bar":
        n_groups = len(x_labels)
        n_series = len(dataset.series)
        x_pos = np.arange(n_groups)
        total_w = 0.76
        bar_w = total_w / n_series
        all_vals = [v for s in dataset.series for v in s.values]
        max_v = max(all_vals)

        for idx, s in enumerate(dataset.series):
            offset = (idx - (n_series - 1) / 2.0) * bar_w
            color = palette[idx % len(palette)]
            bars = ax.bar(
                x_pos + offset,
                s.values,
                width=bar_w * 0.92,
                label=s.name,
                color=color,
                edgecolor=fg_color,
                linewidth=0.5,
                zorder=3,
            )
            for bar, v in zip(bars, s.values):
                ax.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    v + max_v * 0.02,
                    _format_num(v, dataset.complexity),
                    ha="center",
                    va="bottom",
                    fontsize=7.2 if n_series >= 3 else 8.0,
                    color=fg_color,
                )

        ax.set_ylim(0, max_v * 1.26)
        ax.set_xticks(x_pos)
        rot = 20 if n_groups > 5 else 0
        ax.set_xticklabels(x_labels, rotation=rot, ha="right" if rot else "center", fontsize=9.5, color=fg_color)
        leg = ax.legend(frameon=True, facecolor=bg_color, edgecolor=grid_color, fontsize=8.5, loc="upper right")
        for text in leg.get_texts():
            text.set_color(fg_color)
        ax.yaxis.grid(True, linestyle="--", alpha=0.8, color=grid_color, zorder=0)

    elif ctype == "line":
        vals = dataset.series[0].values
        x_pos = np.arange(len(x_labels))
        ax.plot(
            x_pos,
            vals,
            color=accent_color,
            linewidth=2.3,
            marker="o",
            markersize=6.2,
            markerfacecolor=bg_color,
            markeredgewidth=2.0,
            markeredgecolor=accent_color,
            zorder=3,
        )
        min_v, max_v = min(vals), max(vals)
        span = max(max_v - min_v, 10.0)
        ax.set_ylim(max(0.0, min_v - span * 0.2), max_v + span * 0.25)
        ax.set_xticks(x_pos)
        rot = 25 if len(x_labels) > 7 else 0
        ax.set_xticklabels(x_labels, rotation=rot, ha="right" if rot else "center", fontsize=9.5, color=fg_color)
        for x, v in zip(x_pos, vals):
            ax.annotate(
                _format_num(v, dataset.complexity),
                (x, v),
                textcoords="offset points",
                xytext=(0, 8),
                ha="center",
                fontsize=8.2,
                fontweight="bold",
                color=fg_color,
            )
        ax.grid(True, linestyle="--", alpha=0.75, color=grid_color, zorder=0)

    elif ctype == "pie":
        vals = dataset.series[0].values
        colors = [palette[i % len(palette)] for i in range(len(vals))]
        wedges, texts, autotexts = ax.pie(
            vals,
            labels=x_labels,
            autopct=lambda p: f"{p:.1f}%" if dataset.complexity == "high" else f"{int(round(p))}%",
            startangle=135,
            colors=colors,
            pctdistance=0.72,
            labeldistance=1.12,
            wedgeprops={"edgecolor": bg_color, "linewidth": 1.6},
            textprops={"color": fg_color, "fontsize": 9.2},
        )
        for idx, at in enumerate(autotexts):
            # Contrast-aware autotext color
            if is_dark:
                at.set_color("#050505" if idx in (0, 1, 2, 4, 6) else "#F5F5F5")
            else:
                at.set_color("#FFFFFF" if idx in (0, 1, 3, 4, 5, 7) else "#111111")
            at.set_fontsize(8.4)
            at.set_fontweight("bold")
        ax.axis("equal")

    elif ctype == "scatter":
        x_coords = dataset.metadata["x_coords"]
        y_vals = dataset.series[0].values
        point_labels = dataset.metadata["point_labels"]
        ax.scatter(
            x_coords,
            y_vals,
            s=68,
            color=accent_color,
            edgecolors=fg_color,
            linewidths=0.9,
            zorder=4,
        )
        min_x, max_x = min(x_coords), max(x_coords)
        min_y, max_y = min(y_vals), max(y_vals)
        x_pad = max((max_x - min_x) * 0.14, 5.0)
        y_pad = max((max_y - min_y) * 0.18, 5.0)
        ax.set_xlim(min_x - x_pad, max_x + x_pad)
        ax.set_ylim(max(0.0, min_y - y_pad), max_y + y_pad)
        for px, py, plabel in zip(x_coords, y_vals, point_labels):
            ax.annotate(
                f"{plabel} ({_format_num(py, dataset.complexity)})",
                (px, py),
                textcoords="offset points",
                xytext=(5, 6),
                fontsize=7.8,
                fontweight="bold",
                color=fg_color,
            )
        ax.grid(True, linestyle="--", alpha=0.75, color=grid_color, zorder=0)

    if ctype != "pie":
        ax.set_xlabel(dataset.x_label, fontsize=10, color=muted_color, labelpad=8)
        ax.set_ylabel(dataset.y_label, fontsize=10, color=muted_color, labelpad=8)
        ax.tick_params(axis="y", colors=muted_color, labelsize=9)
        ax.tick_params(axis="x", colors=muted_color, labelsize=9)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(grid_color)
        ax.spines["bottom"].set_color(grid_color)

    ax.set_title(
        dataset.title,
        fontsize=12.0,
        fontweight="bold",
        color=fg_color,
        pad=16,
        loc="left",
    )
    fig.text(
        0.985,
        0.965,
        dataset.chart_id,
        ha="right",
        va="top",
        fontsize=7.5,
        color=muted_color,
        family="monospace",
    )

    fig.tight_layout()
    fig.savefig(out_path, dpi=160, facecolor=bg_color)
    plt.close(fig)
    return out_path
