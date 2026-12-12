#!/usr/bin/env python3
"""Build the Phase 5 main-result table from scored E1 runs only.

No metric is invented here: every row is read from
``results/runs/phase5-e1-*/scored/metrics.json``.  Missing runs are listed as
missing rather than filled.
"""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "results" / "runs"
OUT = ROOT / "results" / "summary"
MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
SPLITS = ("test2014", "test2016", "test2019")
FIELDS = (
    "run_id",
    "model_id",
    "split",
    "norm_em",
    "raw_em",
    "ser",
    "ned",
    "render_rate",
    "failure_rate",
    "p50_ms",
    "p95_ms",
    "samples",
    "source",
)


def load() -> list[dict]:
    rows = []
    for path in sorted(RUNS.glob("phase5-e1-*/scored/metrics.json")):
        data = json.loads(path.read_text())
        rows.append(
            {
                **data,
                "source": path.parent.parent.relative_to(ROOT).as_posix(),
            }
        )
    return rows


def pooled(rows: list[dict]) -> list[dict]:
    result = []
    for model in MODELS:
        model_rows = [row for row in rows if row.get("model_id") == model]
        total = sum(int(row.get("samples") or 0) for row in model_rows)
        if not total:
            continue
        entry = {
            "model_id": model,
            "samples": total,
            "splits": len(model_rows),
        }
        for key in ("norm_em", "raw_em", "ser", "ned", "render_rate", "failure_rate"):
            entry[key] = sum(
                float(row.get(key) or 0) * int(row.get("samples") or 0)
                for row in model_rows
            ) / total
        result.append(entry)
    return result


def main() -> None:
    rows = load()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "main_results.json").write_text(
        json.dumps(
            {
                "generated_at": datetime.now(UTC).isoformat(),
                "scope": "phase5 E1 official test only",
                "runs": rows,
                "pooled": pooled(rows),
                "missing": [
                    f"phase5-e1-{model}-{split}"
                    for split in SPLITS
                    for model in MODELS
                    if not any(
                        row.get("run_id") == f"phase5-e1-{model}-{split}"
                        for row in rows
                    )
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    with (OUT / "main_results.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in sorted(rows, key=lambda item: (item.get("model_id"), item.get("split"))):
            writer.writerow(row)
    print(
        json.dumps(
            {
                "runs": len(rows),
                "pooled": pooled(rows),
                "missing": [
                    f"phase5-e1-{model}-{split}"
                    for split in SPLITS
                    for model in MODELS
                    if not any(
                        row.get("run_id") == f"phase5-e1-{model}-{split}"
                        for row in rows
                    )
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
