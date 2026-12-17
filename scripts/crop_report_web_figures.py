#!/usr/bin/env python3
"""Crop key interface regions from real CogniVerse Web screenshots for the report."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/report/latex/figures"
SOURCES = {
    "web_workbench.png": ROOT / "reports/phase6/web-workbench.png",
    "web_multicrop.png": ROOT / "reports/phase6/web-multicrop.png",
    "web_markdown.png": ROOT / "reports/phase6/web-markdown.png",
    "web_content.png": ROOT / "reports/phase6/web-content.png",
    "web_dashboard.png": ROOT / ".cache/report_build/web_original/web_dashboard.png",
    "web_e3_review.png": ROOT / ".cache/report_build/web_original/web_e3_review.png",
}
# Boxes are pixel coordinates in the original screenshots.  Each crop excludes
# the repeated header/sidebar or secondary pane and retains the interface area
# discussed in the report.
CROPS = {
    # Workbench: note editor/preview + formula recognition panel, drop left list and header.
    "web_workbench.png": (300, 92, 1484, 960),
    # Multi-region: the recognition panel with 3 boxes, model checkboxes and grouped results.
    "web_multicrop.png": (1100, 78, 1588, 800),
    # Markdown: editor + preview columns only.
    "web_markdown.png": (302, 78, 1130, 850),
    # Content insertion: editor + preview columns, code/image/table rendering.
    "web_content.png": (302, 78, 1130, 1104),
    # Dashboard: header removed; metrics explanation + plan status + live monitor.
    "web_dashboard.png": (10, 52, 1590, 872),
    # E3 review: filters + sample list + detail/review form, drop summary charts.
    "web_e3_review.png": (10, 200, 1590, 910),
}


def main() -> None:
    for name, box in CROPS.items():
        src = SOURCES[name]
        with Image.open(src) as im:
            crop = im.crop(box)
            crop.save(OUT / name)
            print(name, im.size, "->", crop.size)


if __name__ == "__main__":
    main()
