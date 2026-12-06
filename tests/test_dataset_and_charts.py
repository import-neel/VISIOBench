"""Tests for synthetic dataset and chart image generation."""

from __future__ import annotations

from pathlib import Path
from PIL import Image

from backend.chart_generator import render_chart_image
from backend.dataset_generator import generate_single_dataset


def test_reproducibility_by_seed():
    ds1 = generate_single_dataset("c1", "b1", "bar", "medium", seed=123)
    ds2 = generate_single_dataset("c1", "b1", "bar", "medium", seed=123)
    assert ds1.title == ds2.title
    assert ds1.x_values == ds2.x_values
    assert ds1.series[0].values == ds2.series[0].values


def test_all_chart_types_and_complexities():
    for ctype in ("bar", "line", "grouped_bar", "pie", "scatter"):
        for comp in ("low", "medium", "high"):
            ds = generate_single_dataset(f"c_{ctype}_{comp}", "b_test", ctype, comp, seed=42)
            assert len(ds.x_values) >= 3
            assert len(ds.records) == len(ds.x_values)
            if ctype == "pie":
                assert abs(sum(ds.series[0].values) - 100.0) <= 0.2
            if ctype == "grouped_bar":
                assert len(ds.series) >= 2
            if ctype == "scatter":
                assert "x_coords" in ds.metadata
                assert "pearson_r" in ds.metadata


def test_render_chart_images(tmp_path: Path):
    for ctype in ("bar", "line", "grouped_bar", "pie", "scatter"):
        for theme in ("publication_light", "editorial_dark"):
            ds = generate_single_dataset(f"img_{ctype}_{theme}", "b_img", ctype, "medium", seed=77)
            out = render_chart_image(ds, output_dir=tmp_path, theme=theme)
            assert out.exists()
            assert out.stat().st_size > 2000
            with Image.open(out) as im:
                w, h = im.size
                assert w > 400 and h > 300
