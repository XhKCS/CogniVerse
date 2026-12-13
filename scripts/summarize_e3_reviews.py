#!/usr/bin/env python3
"""Summarize the human E3 review export without changing any label."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "reports" / "phase5" / "e3_manual_review_web.csv"
OUT = ROOT / "results" / "summary" / "e3_review_results.json"
ERROR_TYPES = ("substitution", "missing", "extra", "structure", "invalid_truncated", "other")


def read_rows() -> list[dict]:
    with SOURCE.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def main() -> None:
    rows = read_rows()
    if len(rows) != 104:
        raise SystemExit(f"expected 104 review rows, got {len(rows)}")
    reviewed = [row for row in rows if row["saved_review_status"] == "reviewed"]
    if len(reviewed) != len(rows):
        raise SystemExit(f"only {len(reviewed)}/104 rows are reviewed")
    errors = [row for row in rows if row["subset"].endswith("error_sample")]
    cross = [row for row in rows if row["subset"] == "e1_cross_model"]
    qa = [row for row in rows if row["subset"] == "e2_correct_qa"]

    def types(rows: list[dict]) -> dict[str, int]:
        return dict(Counter(item for row in rows for item in row["saved_error_types"].split("|") if item))

    def auto_types(rows: list[dict]) -> dict[str, int]:
        return dict(Counter(item for row in rows for item in row["auto_types"].split("|") if item))

    def set_of(value: str) -> set[str]:
        return {item for item in value.split("|") if item}

    same = sum(set_of(row["auto_types"]) == set_of(row["saved_error_types"]) for row in errors)
    format_only = [
        row for row in errors
        if any(word in row["saved_notes"] for word in ("不能算", "只是", "仅仅"))
    ]
    result = {
        "source": str(SOURCE.relative_to(ROOT)),
        "reviewer": "reviewer1",
        "review_mode": "human_single_reviewer_completed",
        "human_reviewed": True,
        "two_person_reviewed": False,
        "reviewer2": "pending",
        "n": len(rows),
        "reviewed": len(reviewed),
        "subsets": dict(Counter(row["subset"] for row in rows)),
        "models": dict(Counter(row["model"] for row in rows)),
        "error_sample_n": len(errors),
        "error_types_manual": types(errors),
        "error_types_auto": auto_types(errors),
        "auto_manual_exact_agreement": {
            "same": same,
            "total": len(errors),
            "rate": same / len(errors),
        },
        "by_model_error_types": {
            model: types([row for row in errors if row["model"] == model])
            for model in sorted({row["model"] for row in errors})
        },
        "special_flags_error_sample": {
            field: dict(Counter(row[f"saved_{field}"] for row in errors))
            for field in ("simplification_or_correction", "script_attachment", "denominator_scope")
        },
        "data_issue": dict(Counter(row["saved_data_issue"] for row in rows)),
        "data_issue_none_checked": sum(row["saved_data_issue"] == "none" for row in rows),
        "notes_nonempty": sum(bool(row["saved_notes"].strip()) for row in rows),
        "format_only_notes": {
            "n": len(format_only),
            "review_ids": [row["review_id"] for row in format_only],
            "notes": [row["saved_notes"] for row in format_only],
        },
        "cross_model_notes": sum(bool(row["saved_notes"].strip()) for row in cross),
        "reviewed_at_max": max(row["saved_updated_at"] for row in rows),
        "error_types": list(ERROR_TYPES),
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
