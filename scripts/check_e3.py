#!/usr/bin/env python3
"""Check E3 counts, sample reproducibility and provisional-review status."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def main() -> None:
    groups = read_csv(ROOT / "results" / "summary" / "e3_group_metrics.csv")
    errors = read_csv(ROOT / "reports" / "phase5" / "e3_error_auto.csv")
    review = read_csv(ROOT / "reports" / "phase5" / "e3_manual_review.csv")
    summary = json.loads((ROOT / "results" / "summary" / "e3_review_summary.json").read_text())
    problems = []
    if not groups:
        problems.append("empty group metrics")
    if Counter(row["corpus"] for row in errors) != Counter({"E1": 5230, "E2": 1131}):
        problems.append(f"error coverage mismatch: {Counter(row['corpus'] for row in errors)}")
    expected = Counter({"e1_error_sample": 30, "e2_error_sample": 40, "e1_cross_model": 20, "e2_correct_qa": 14})
    if Counter(row["subset"] for row in review) != expected:
        problems.append(f"review sample mismatch: {Counter(row['subset'] for row in review)}")
    if len({row["review_id"] for row in review}) != len(review):
        problems.append("duplicate review_id")
    if summary.get("human_reviewed") is not True or summary.get("reviewer2") != "pending":
        problems.append("single-review status is inconsistent")
    if summary.get("review_mode") != "human_single_reviewer_completed":
        problems.append("review_mode is not human_single_reviewer_completed")
    if summary.get("two_person_reviewed") is not False:
        problems.append("two-person review must remain false")
    if any(row["data_issue"] == "pending" for row in review):
        problems.append("data_issue still pending")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(json.dumps({
        "group_rows": len(groups),
        "error_rows": len(errors),
        "review_rows": len(review),
        "review_subsets": dict(Counter(row["subset"] for row in review)),
        "review_mode": summary["review_mode"],
        "human_reviewed": summary["human_reviewed"],
        "two_person_reviewed": summary["two_person_reviewed"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
