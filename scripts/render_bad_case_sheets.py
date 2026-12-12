#!/usr/bin/env python3
"""Render actual E1/E2 prediction failures into report contact sheets."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "phase7"
FONT_PATH = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
FONT_BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

E1_CASES = [
    ("bttr", "test2014", "crohme_test2014_18_em_12"),
    ("bttr", "test2014", "crohme_test2014_18_em_2"),
    ("qwen3vl_zero", "test2014", "crohme_test2014_20_em_27"),
    ("qwen3vl_zero", "test2014", "crohme_test2014_18_em_2"),
    ("qwen3vl_lora", "test2014", "crohme_test2014_18_em_0"),
    ("qwen3vl_lora", "test2014", "crohme_test2014_18_em_22"),
]
E2_CASES = [
    ("bttr", "photo_test", "photo_test_0001"),
    ("qwen3vl_zero", "photo_test", "photo_test_0015"),
    ("qwen3vl_lora", "photo_test", "photo_test_0017"),
]
MODEL_LABEL = {
    "bttr": "M1 BTTR",
    "bttr_seed7": "AUX seed7",
    "qwen3vl_zero": "M2 Qwen zero-shot",
    "qwen3vl_lora": "M3 Qwen LoRA",
}


def font(size: int, bold: bool = False):
    try:
        return ImageFont.truetype(str(FONT_BOLD if bold else FONT_PATH), size)
    except OSError:
        return ImageFont.load_default()


def load_rows(split: str) -> dict[str, dict]:
    return {
        row["sample_id"]: row
        for row in map(json.loads, (ROOT / "data/manifests" / f"{split}.jsonl").open())
    }


def run_data(model: str, split: str) -> tuple[dict[str, dict], dict[str, dict]]:
    run = ROOT / "results" / "runs" / f"phase5-e1-{model}-{split}" if split != "photo_test" else ROOT / "results" / "runs" / f"phase5-e2-{model}-photo_test"
    samples = {r["sample_id"]: r for r in map(json.loads, (run / "scored/sample_metrics.jsonl").open())}
    preds = {r["sample_id"]: r for r in map(json.loads, (run / "predictions.jsonl").open())}
    return samples, preds


def truncate(text: str, size: int) -> str:
    return text if len(text) <= size else text[: size - 1] + "…"


def card(model: str, split: str, sample_id: str, cache: dict) -> Image.Image:
    key = (model, split)
    if key not in cache:
        cache[key] = run_data(model, split)
    samples, preds = cache[key]
    manifest = load_rows(split)
    row = manifest[sample_id]
    pred = preds[sample_id]
    metric = samples[sample_id]
    width, height = 440, 250
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, width - 1, height - 1], outline="#d8d3c7")
    image_path = ROOT / "data" / row["image_path"]
    with Image.open(image_path) as opened:
        photo = opened.convert("RGB")
        photo.thumbnail((width - 18, 125))
        image.paste(photo, ((width - photo.width) // 2, 26))
    draw.rectangle([0, 0, width - 1, 24], fill="#f3f0e9")
    draw.text((7, 5), f"{MODEL_LABEL[model]} · {sample_id}", font=font(10, True), fill="#1f1f1d")
    draw.text((7, 158), f"Gold: {truncate(row['latex_target'], 52)}", font=font(9), fill="#1f5f8b")
    draw.text((7, 178), f"Pred: {truncate(pred['latex_pred'], 52)}", font=font(9), fill="#a33a2a")
    draw.text((7, 198), f"status={pred['status']} · edits={metric.get('symbol_edits')}/{metric.get('target_tokens')}", font=font(9), fill="#4d4a44")
    draw.text((7, 216), f"tags={'/'.join(row.get('tags', [])) or 'plain'}", font=font(9), fill="#6b675f")
    return image


def sheet(cases: list[tuple[str, str, str]], out: Path) -> None:
    cache: dict = {}
    cols = 3
    rows = (len(cases) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * 440, rows * 250), "white")
    for index, (model, split, sample_id) in enumerate(cases):
        canvas.paste(card(model, split, sample_id, cache), ((index % cols) * 440, (index // cols) * 250))
    OUT.mkdir(parents=True, exist_ok=True)
    canvas.save(out, quality=92)
    print(out, canvas.size)


def main() -> None:
    sheet(E1_CASES, OUT / "bad_cases_e1.png")
    sheet(E2_CASES, OUT / "bad_cases_e2.png")


if __name__ == "__main__":
    main()
