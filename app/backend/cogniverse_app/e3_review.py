"""Read-only E3 analysis plus reviewer state stored separately from the CSV."""

from __future__ import annotations

import csv
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from cogniverse.common.files import safe_path

from .config import Settings
from .db import reader, transaction

REVIEW_CSV = Path("reports/phase5/e3_manual_review.csv")
GROUP_JSON = Path("results/summary/e3_group_metrics.json")
REVIEW_SUMMARY = Path("results/summary/e3_review_summary.json")
EXPORT_CSV = Path("reports/phase5/e3_manual_review_web.csv")
FIGURES = {
    "e1_structure": "reports/phase5/e3_e1_structure.png",
    "e1_length": "reports/phase5/e3_e1_length.png",
    "e2_structure": "reports/phase5/e3_e2_structure.png",
    "e2_length": "reports/phase5/e3_e2_length.png",
    "error_types": "reports/phase5/e3_error_types.png",
    "cross_model": "reports/phase5/e3_cross_model.png",
    "e2_error_sheet": "reports/phase5/e3_e2_error_sheet.png",
    "e2_qa_sheet": "reports/phase5/e3_e2_qa_sheet.png",
}
ERROR_TYPES = ("substitution", "missing", "extra", "structure", "invalid_truncated", "other")
FLAG_VALUES = {"not_observed", "candidate", "confirmed", "unsure"}
DATA_ISSUES = {"", "none", "photo_mismatch", "label_error", "unreadable", "unsure"}
REVIEWER_RE = re.compile(r"[^\x00-\x1f]{1,64}\Z")


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _load_manifests(settings: Settings) -> dict[tuple[str, str], dict]:
    rows = {}
    for split in ("test2014", "test2016", "test2019", "photo_test"):
        path = settings.data_root / "manifests" / f"{split}.jsonl"
        if not path.is_file():
            continue
        with path.open(encoding="utf-8") as file:
            for line in file:
                if line.strip():
                    row = json.loads(line)
                    rows[(split, row["sample_id"])] = row
    return rows


def _load_raw_predictions(settings: Settings) -> dict[tuple[str, str, str], str]:
    """Map (split, sample_id, model) to the model's untrimmed raw output."""
    result: dict[tuple[str, str, str], str] = {}
    for model in ("bttr", "qwen3vl_zero", "qwen3vl_lora", "bttr_seed7"):
        if model == "bttr_seed7":
            paths = [("photo_test", settings.project_root / "results" / "runs" / f"phase5-e2-{model}-photo_test" / "predictions.jsonl")]
        else:
            paths = [
                (split, settings.project_root / "results" / "runs" / f"phase5-e1-{model}-{split}" / "predictions.jsonl")
                for split in ("test2014", "test2016", "test2019")
            ]
            paths.append(("photo_test", settings.project_root / "results" / "runs" / f"phase5-e2-{model}-photo_test" / "predictions.jsonl"))
        for split, path in paths:
            if not path.is_file():
                continue
            with path.open(encoding="utf-8") as file:
                for line in file:
                    if line.strip():
                        item = json.loads(line)
                        result[(split, item["sample_id"], model)] = item.get("raw_output", "")
    return result


def _image_path(settings: Settings, row: dict, manifests: dict) -> Path | None:
    manifest = manifests.get((row["split"], row["sample_id"]))
    if not manifest:
        return None
    path = safe_path(settings.data_root, manifest["image_path"])
    return path if path.is_file() else None


def _saved_rows(settings: Settings, reviewer: str) -> dict[str, dict]:
    with reader(settings.db_path) as connection:
        rows = connection.execute(
            "SELECT * FROM e3_reviews WHERE reviewer = ?", (reviewer,)
        ).fetchall()
    output = {}
    for row in rows:
        item = dict(row)
        try:
            item["error_types"] = json.loads(item.pop("error_types_json"))
        except ValueError:
            item["error_types"] = []
        output[item["review_id"]] = item
    return output


def _default_review(row: dict, reviewer: str) -> dict:
    return {
        "reviewer": reviewer,
        "error_types": [item for item in (row.get("auto_types") or "").split("|") if item in ERROR_TYPES],
        "simplification_or_correction": "candidate" if row.get("auto_simplification") == "1" else "not_observed",
        "script_attachment": "candidate" if row.get("auto_script") == "1" else "not_observed",
        "denominator_scope": "candidate" if row.get("auto_denominator") == "1" else "not_observed",
        "data_issue": row.get("data_issue") or "",
        "notes": "",
        "review_status": "pending",
        "updated_at": None,
    }


def _merge(row: dict, saved: dict, manifests: dict | None = None, raw: dict | None = None) -> dict:
    review = _default_review(row, saved.get("reviewer", "reviewer1"))
    if saved:
        review.update(
            error_types=saved.get("error_types", review["error_types"]),
            simplification_or_correction=saved.get("simplification_or_correction", review["simplification_or_correction"]),
            script_attachment=saved.get("script_attachment", review["script_attachment"]),
            denominator_scope=saved.get("denominator_scope", review["denominator_scope"]),
            data_issue=saved.get("data_issue", review["data_issue"]),
            notes=saved.get("notes", ""),
            review_status=saved.get("review_status", "pending"),
            updated_at=saved.get("updated_at"),
        )
    return {
        "review_id": row["review_id"],
        "subset": row["subset"],
        "model": row["model"],
        "corpus": row["corpus"],
        "split": row["split"],
        "sample_id": row["sample_id"],
        "writer_id": row.get("writer_id", ""),
        "category": row.get("category", ""),
        "tags": [tag for tag in (row.get("tags") or "").split("|") if tag],
        "target_tokens": int(row.get("target_tokens") or 0),
        "gold": row.get("gold", ""),
        "gold_raw": (manifests or {}).get((row["split"], row["sample_id"]), {}).get("latex_raw") or row.get("gold", ""),
        "pred": row.get("pred", ""),
        "pred_raw": (raw or {}).get((row["split"], row["sample_id"], row["model"]), ""),
        "m1_pred": row.get("m1_pred", ""),
        "m1_raw": (raw or {}).get((row["split"], row["sample_id"], "bttr"), ""),
        "m2_pred": row.get("m2_pred", ""),
        "m2_raw": (raw or {}).get((row["split"], row["sample_id"], "qwen3vl_zero"), ""),
        "m3_pred": row.get("m3_pred", ""),
        "m3_raw": (raw or {}).get((row["split"], row["sample_id"], "qwen3vl_lora"), ""),
        "bucket": row.get("bucket", ""),
        "auto_types": [item for item in (row.get("auto_types") or "").split("|") if item],
        "image_url": f"/api/v1/e3/reviews/{row['review_id']}/image",
        "saved_review": review,
    }


def list_reviews(
    settings: Settings,
    *,
    reviewer: str,
    subset: str | None = None,
    status: str | None = None,
    query: str | None = None,
    offset: int = 0,
    limit: int = 20,
) -> dict:
    if not REVIEWER_RE.fullmatch(reviewer):
        raise ValueError("复核人名称必须为 1–64 个可见字符")
    rows = _read_csv(settings.project_root / REVIEW_CSV)
    if not rows:
        raise FileNotFoundError("E3 复核表尚未生成")
    saved = _saved_rows(settings, reviewer)
    manifests = _load_manifests(settings)
    raw = _load_raw_predictions(settings)
    merged = [_merge(row, saved.get(row["review_id"], {}), manifests, raw) for row in rows]
    if subset:
        merged = [row for row in merged if row["subset"] == subset]
    if status == "pending":
        merged = [row for row in merged if row["saved_review"]["review_status"] != "reviewed"]
    elif status == "reviewed":
        merged = [row for row in merged if row["saved_review"]["review_status"] == "reviewed"]
    if query:
        needle = query.casefold()
        merged = [
            row for row in merged
            if needle in " ".join(
                [row["review_id"], row["sample_id"], row["gold"], row["pred"], row["m1_pred"], row["m2_pred"], row["m3_pred"], " ".join(row["tags"])]
            ).casefold()
        ]
    total_all = len(rows)
    total = len(merged)
    page = merged[offset : offset + limit]
    reviewed = sum(row["saved_review"]["review_status"] == "reviewed" for row in merged)
    return {
        "reviewer": reviewer,
        "total_all": total_all,
        "filtered": total,
        "reviewed_in_filter": reviewed,
        "offset": offset,
        "limit": limit,
        "subset": subset,
        "status": status,
        "query": query,
        "rows": page,
        "subsets": _counts(rows, "subset"),
    }


def _counts(rows: list[dict], field: str) -> dict[str, int]:
    result: dict[str, int] = {}
    for row in rows:
        value = row.get(field) or ""
        result[value] = result.get(value, 0) + 1
    return result


def save_review(
    settings: Settings,
    review_id: str,
    *,
    reviewer: str,
    error_types: list[str],
    simplification_or_correction: str,
    script_attachment: str,
    denominator_scope: str,
    data_issue: str,
    notes: str,
    review_status: str,
) -> dict:
    if not REVIEWER_RE.fullmatch(reviewer):
        raise ValueError("复核人名称必须为 1–64 个可见字符")
    rows = {row["review_id"]: row for row in _read_csv(settings.project_root / REVIEW_CSV)}
    if review_id not in rows:
        raise FileNotFoundError(f"复核样本不存在：{review_id}")
    errors = [item for item in error_types if item in ERROR_TYPES]
    if len(errors) != len(set(errors)):
        raise ValueError("错误类型不能重复")
    for value in (simplification_or_correction, script_attachment, denominator_scope):
        if value not in FLAG_VALUES:
            raise ValueError("特殊标记取值非法")
    if data_issue not in DATA_ISSUES:
        raise ValueError("数据问题取值非法")
    if review_status not in {"pending", "reviewed"}:
        raise ValueError("复核状态非法")
    if len(notes) > 4000:
        raise ValueError("备注不能超过 4000 字符")
    timestamp = _now()
    with transaction(settings.db_path) as connection:
        connection.execute(
            """
            INSERT INTO e3_reviews
              (review_id, reviewer, error_types_json, simplification_or_correction,
               script_attachment, denominator_scope, data_issue, notes, review_status, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(review_id, reviewer) DO UPDATE SET
              error_types_json=excluded.error_types_json,
              simplification_or_correction=excluded.simplification_or_correction,
              script_attachment=excluded.script_attachment,
              denominator_scope=excluded.denominator_scope,
              data_issue=excluded.data_issue,
              notes=excluded.notes,
              review_status=excluded.review_status,
              updated_at=excluded.updated_at
            """,
            (
                review_id, reviewer, json.dumps(errors, ensure_ascii=False),
                simplification_or_correction, script_attachment, denominator_scope,
                data_issue, notes, review_status, timestamp,
            ),
        )
    saved = _saved_rows(settings, reviewer).get(review_id, {})
    return _merge(rows[review_id], saved, _load_manifests(settings), _load_raw_predictions(settings))


def image_for(settings: Settings, review_id: str) -> Path:
    rows = {row["review_id"]: row for row in _read_csv(settings.project_root / REVIEW_CSV)}
    row = rows.get(review_id)
    if not row:
        raise FileNotFoundError(f"复核样本不存在：{review_id}")
    path = _image_path(settings, row, _load_manifests(settings))
    if not path:
        raise FileNotFoundError(f"图片不存在：{review_id}")
    return path


def summary(settings: Settings, reviewer: str) -> dict:
    if not REVIEWER_RE.fullmatch(reviewer):
        raise ValueError("复核人名称必须为 1–64 个可见字符")
    group_path = settings.project_root / GROUP_JSON
    summary_path = settings.project_root / REVIEW_SUMMARY
    groups = json.loads(group_path.read_text()) if group_path.is_file() else {}
    base = json.loads(summary_path.read_text()) if summary_path.is_file() else {}
    rows = _read_csv(settings.project_root / REVIEW_CSV)
    saved = _saved_rows(settings, reviewer)
    reviewed = sum(saved.get(row["review_id"], {}).get("review_status") == "reviewed" for row in rows)
    base.update(
        {
            "reviewer": reviewer,
            "progress": {"total": len(rows), "reviewed": reviewed, "pending": len(rows) - reviewed},
            "subsets": _counts(rows, "subset"),
            "saved_reviews": len(saved),
            "figures": {key: f"/api/v1/e3/figure/{key}" for key in FIGURES},
        }
    )
    return {"summary": base, "analysis": groups}


def figure_path(settings: Settings, name: str) -> Path:
    relative = FIGURES.get(name)
    if not relative:
        raise FileNotFoundError("未知 E3 图")
    path = settings.project_root / relative
    if not path.is_file():
        raise FileNotFoundError("E3 图未生成")
    return path


def export_csv(settings: Settings, reviewer: str) -> tuple[Path, str]:
    rows = _read_csv(settings.project_root / REVIEW_CSV)
    saved = _saved_rows(settings, reviewer)
    fields = list(rows[0].keys()) + [
        "saved_reviewer", "saved_error_types", "saved_simplification_or_correction",
        "saved_script_attachment", "saved_denominator_scope", "saved_data_issue",
        "saved_notes", "saved_review_status", "saved_updated_at",
    ] if rows else []
    out = []
    for row in rows:
        review = saved.get(row["review_id"], {})
        out.append({
            **row,
            "saved_reviewer": reviewer,
            "saved_error_types": "|".join(review.get("error_types", [])),
            "saved_simplification_or_correction": review.get("simplification_or_correction", ""),
            "saved_script_attachment": review.get("script_attachment", ""),
            "saved_denominator_scope": review.get("denominator_scope", ""),
            "saved_data_issue": review.get("data_issue", ""),
            "saved_notes": review.get("notes", ""),
            "saved_review_status": review.get("review_status", "pending"),
            "saved_updated_at": review.get("updated_at") or "",
        })
    path = settings.project_root / EXPORT_CSV
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(out)
    return path, path.read_text(encoding="utf-8")
