#!/usr/bin/env python3
"""Build hard-case ID lists from the official train pool, without training.

Hard-case definition (documented, reproducible):
  nested OR integral_sum OR token_count >= 20 OR (# of '_' + '^' >= 3)

The adapter's own val441 is used as a clean-ish development split because the
adapter was not trained on it; IDs that occur in adapter val are excluded from
the incremental-training list.  Official test is never used here.
"""

from __future__ import annotations

import gzip
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT.parent / "cv_bundle" / "manifests"
OUT = ROOT / "data" / "hard_cases"


def load_our_rows() -> dict[str, dict]:
    rows = {}
    for split in ("train", "val"):
        for line in (ROOT / "data" / "manifests" / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            rows[row["source_id"]] = row
    return rows


def load_ids(name: str) -> set[str]:
    path = CV / f"{name}.jsonl.gz"
    with gzip.open(path, "rt", encoding="utf-8") as file:
        return {json.loads(line)["id"].split("/", 1)[-1] for line in file if line.strip()}


def reasons(row: dict) -> list[str]:
    latex = row["latex_raw"]
    found = []
    if "nested" in row["tags"]:
        found.append("nested")
    if "integral_sum" in row["tags"]:
        found.append("integral_sum")
    if row["token_count"] >= 20:
        found.append("long>=20")
    if latex.count("_") + latex.count("^") >= 3:
        found.append("scripts>=3")
    return found


def main() -> None:
    rows = load_our_rows()
    adapter_train = load_ids("train")
    adapter_val = load_ids("val")
    hard_train = [
        row for row in rows.values()
        if row["split"] == "train"
        and row["source_id"] not in adapter_val
        and reasons(row)
    ]
    hard_dev = [
        rows[source]
        for source in adapter_val
        if source in rows and reasons(rows[source])
    ]
    general_dev = [
        rows[source]
        for source in adapter_val
        if source in rows and not reasons(rows[source])
    ]
    # Never put official test IDs in these lists.
    assert all(row["split"] in {"train", "val"} for row in hard_train + hard_dev + general_dev)
    OUT.mkdir(parents=True, exist_ok=True)

    def write(name: str, source: list[dict]) -> None:
        with (OUT / f"{name}.jsonl").open("w", encoding="utf-8") as file:
            for row in sorted(source, key=lambda item: item["sample_id"]):
                file.write(
                    json.dumps(
                        {
                            "sample_id": row["sample_id"],
                            "source_id": row["source_id"],
                            "split": row["split"],
                            "latex_target": row["latex_target"],
                            "tags": row["tags"],
                            "token_count": row["token_count"],
                            "hard_reasons": reasons(row),
                            "in_adapter_train": row["source_id"] in adapter_train,
                        },
                        ensure_ascii=False,
                        sort_keys=True,
                    )
                    + "\n"
                )

    write("hard_train", hard_train)
    write("hard_dev", hard_dev)
    write("general_dev", general_dev)
    summary = {
        "created_at": datetime.now(UTC).isoformat(),
        "criteria": "nested OR integral_sum OR token_count>=20 OR (#_ + #^)>=3",
        "source": "CROHME official train; official test not used",
        "adapter_train_count": len(adapter_train),
        "adapter_val_count": len(adapter_val),
        "hard_train": {
            "n": len(hard_train),
            "seen_in_adapter_train": sum(row["source_id"] in adapter_train for row in hard_train),
            "unseen_in_adapter_train": sum(row["source_id"] not in adapter_train for row in hard_train),
            "tags": dict(Counter(tag for row in hard_train for tag in row["tags"])),
        },
        "hard_dev": {
            "n": len(hard_dev),
            "source": "adapter val441 (not in adapter training)",
            "tags": dict(Counter(tag for row in hard_dev for tag in row["tags"])),
        },
        "general_dev": {
            "n": len(general_dev),
            "source": "adapter val441 non-hard remainder",
        },
        "note": "These are ID lists for a controlled pilot; no training or test evaluation was run.",
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
