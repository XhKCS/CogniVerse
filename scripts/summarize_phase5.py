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
OFFICIAL = OUT / "structural_exp_rate.json"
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
    "official_exp_rate",
    "structure_rate",
    "official_total",
    "gold_coverage",
    "pred_symlg_coverage",
    "source",
)


def load_official() -> dict[tuple[str, str], dict]:
    """Read the separate official SymLG result file, if it exists."""
    try:
        payload = json.loads(OFFICIAL.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {
        (row.get("model"), row.get("split")): row
        for row in payload.get("results", [])
        if row.get("model") and row.get("split")
    }


def load() -> list[dict]:
    official = load_official()
    rows = []
    for path in sorted(RUNS.glob("phase5-e1-*/scored/metrics.json")):
        data = json.loads(path.read_text())
        extra = official.get((data.get("model_id"), data.get("split")), {})
        rows.append(
            {
                **data,
                "official_exp_rate": extra.get("official_exp_rate"),
                "structure_rate": extra.get("structure_rate"),
                "official_total": extra.get("official_total"),
                "gold_coverage": extra.get("gold_coverage"),
                "pred_symlg_coverage": extra.get("pred_symlg_coverage"),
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
        official_rows = [
            row for row in model_rows if isinstance(row.get("official_exp_rate"), (int, float))
        ]
        official_total = sum(int(row.get("official_total") or 0) for row in official_rows)
        if official_total:
            entry["official_exp_rate"] = sum(
                float(row["official_exp_rate"]) * int(row.get("official_total") or 0)
                for row in official_rows
            ) / official_total
            entry["structure_rate"] = sum(
                float(row.get("structure_rate") or 0) * int(row.get("official_total") or 0)
                for row in official_rows
            ) / official_total
            entry["official_total"] = official_total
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
