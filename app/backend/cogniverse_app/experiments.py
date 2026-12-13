"""Read-only experiment index and live monitor for the local dashboard."""

from __future__ import annotations

import json
import re
import statistics
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from cogniverse.common.files import safe_path

from .config import Settings
from .db import reader


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _read_json(path: Path) -> dict | None:
    try:
        value = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _read_jsonl(path: Path) -> list[dict]:
    rows = []
    try:
        with path.open(encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    rows.append(row)
    except OSError:
        return []
    return rows


def _mtime(path: Path) -> str | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat()
    except OSError:
        return None


def _manifest_count(root: Path, split: str) -> int | None:
    path = root / "data" / "manifests" / f"{split}.jsonl"
    try:
        with path.open("rb") as file:
            return sum(1 for line in file if line.strip())
    except OSError:
        return None


def _gpu_rows() -> list[dict]:
    try:
        output = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=index,name,memory.total,memory.used,memory.free,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=2,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    rows = []
    for line in output.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 6:
            continue
        try:
            rows.append(
                {
                    "index": int(parts[0]),
                    "name": parts[1],
                    "total_mib": int(parts[2]),
                    "used_mib": int(parts[3]),
                    "free_mib": int(parts[4]),
                    "util_pct": int(parts[5]),
                }
            )
        except ValueError:
            continue
    return rows


def _official_result(root: Path, model_id: str | None, split: str | None) -> dict | None:
    """Return the separate official SymLG row for a run, when available."""
    if not model_id or not split:
        return None
    payload = _read_json(root / "results" / "summary" / "structural_exp_rate.json")
    if not payload:
        return None
    for row in payload.get("results", []):
        if row.get("model") == model_id and row.get("split") == split:
            return row
    return None


def _metrics_runs(root: Path) -> list[dict]:
    runs = []
    for path in sorted((root / "results" / "runs").rglob("scored/metrics.json")):
        data = _read_json(path)
        if not data:
            continue
        source = path.parent.parent.relative_to(root).as_posix()
        runs.append(
            {
                **data,
                "source": source,
                "metrics_path": path.relative_to(root).as_posix(),
                "updated_at": _mtime(path),
            }
        )
    return sorted(runs, key=lambda row: row.get("updated_at") or "", reverse=True)


def _training_runs(root: Path) -> list[dict]:
    runs = []
    for run_dir in sorted((root / "checkpoints" / "bttr").glob("*")):
        if not run_dir.is_dir():
            continue
        run_meta = _read_json(run_dir / "run_meta.json")
        if run_meta is None:
            continue
        summary = _read_json(run_dir / "summary.json")
        curve = _read_jsonl(run_dir / "curve.jsonl")
        if not curve and summary:
            curve = [
                {
                    "epoch": row.get("epoch"),
                    "step": row.get("global_step"),
                    "train_loss": row.get("train_loss"),
                    "val_norm_em": row.get("val_norm_em"),
                    "val_ExpRate": row.get("val_exp_rate"),
                }
                for row in summary.get("epoch_metrics", [])
            ]
        latest = curve[-1] if curve else {}
        best_metric = None
        if summary:
            best_metric = summary.get("best_score")
        elif curve:
            values = [row.get("val_norm_em") or row.get("val_ExpRate") for row in curve]
            values = [value for value in values if isinstance(value, (int, float))]
            best_metric = max(values) if values else None
        max_epochs = None
        command = run_meta.get("command") or []
        if "--max-epochs" in command:
            try:
                max_epochs = int(command[command.index("--max-epochs") + 1])
            except (IndexError, ValueError):
                max_epochs = None
        max_epochs = max_epochs or run_meta.get("epochs")
        epoch = latest.get("epoch")
        progress = None
        if isinstance(epoch, (int, float)) and max_epochs:
            progress = min(1.0, max(0.0, (float(epoch) + 1) / float(max_epochs)))
        completed = summary is not None
        if not completed and curve and (run_dir / "best.ckpt").is_file():
            latest_epoch = curve[-1].get("epoch")
            completed = (
                isinstance(latest_epoch, (int, float))
                and isinstance(max_epochs, int)
                and latest_epoch + 1 >= max_epochs
            )
        if completed:
            status = "completed"
        elif run_dir.joinpath("steps.jsonl").exists():
            status = "running"
        else:
            status = "inactive"
        runs.append(
            {
                "run_id": run_dir.name,
                "model": "bttr",
                "status": status,
                "completed": summary is not None,
                "epoch": epoch,
                "step": latest.get("step"),
                "max_epochs": max_epochs,
                "progress": progress,
                "train_loss": latest.get("train_loss"),
                "val_norm_em": latest.get("val_norm_em"),
                "val_exp_rate": latest.get("val_ExpRate"),
                "best_metric": best_metric,
                "best_epoch": (summary or {}).get("best_epoch"),
                "curve": curve,
                "updated_at": _mtime(
                    run_dir / "summary.json"
                    if summary
                    else run_dir / "steps.jsonl"
                ),
                "source": run_dir.relative_to(root).as_posix(),
            }
        )
    return sorted(runs, key=lambda row: row.get("updated_at") or "", reverse=True)


def _plan(root: Path) -> dict | None:
    return _read_json(root / "results" / "experiment_plan.json")


def _plan_status(
    plan: dict | None, runs: list[dict], live: list[dict], photo_count: int = 0
) -> list[dict]:
    if not plan:
        return []
    completed = {row.get("run_id") for row in runs}
    running = {
        row.get("run_id") for row in live if row.get("status") in {"running", "starting"}
    }
    result = []
    for experiment in plan.get("experiments", []):
        expected = experiment.get("runs") or []
        done = [run_id for run_id in expected if run_id in completed]
        active = [run_id for run_id in expected if run_id in running]
        ready = experiment.get("id") == "E2" and photo_count > 0
        blocked = experiment.get("status") == "BLOCKED" and not ready
        if blocked:
            status = "BLOCKED"
        elif expected and len(done) == len(expected):
            status = "COMPLETED"
        elif active:
            status = "RUNNING"
        elif done:
            status = "PARTIAL"
        elif ready:
            status = "READY"
        else:
            status = experiment.get("status") or "PLANNED"
        result.append(
            {
                "id": experiment.get("id"),
                "title": experiment.get("title"),
                "priority": experiment.get("priority"),
                "status": status,
                "expected": len(expected),
                "completed": len(done),
                "running": len(active),
                "runs": expected,
                "note": experiment.get("note"),
            }
        )
    return result


def dashboard(settings: Settings) -> dict:
    root = settings.project_root
    runs = _metrics_runs(root)
    training = _training_runs(root)
    plan = _plan(root)
    live = live_monitor(settings)["evaluations"]
    photo_count = _manifest_count(root, "photo_test") or 0
    return {
        "generated_at": _now(),
        "plan": plan,
        "runs": runs,
        "training": training,
        "plan_status": _plan_status(plan, runs, live, photo_count),
        "counts": {"runs": len(runs), "training": len(training)},
        "data": {
            "val": _manifest_count(root, "val"),
            "test2014": _manifest_count(root, "test2014"),
            "test2016": _manifest_count(root, "test2016"),
            "test2019": _manifest_count(root, "test2019"),
            "photo_test": _manifest_count(root, "photo_test"),
        },
    }


def _evaluation_live(root: Path) -> list[dict]:
    rows = []
    for meta_path in sorted((root / "results" / "runs").rglob("run_meta.json")):
        run_dir = meta_path.parent
        meta = _read_json(meta_path)
        if not meta or not isinstance(meta.get("plan"), dict):
            continue
        plan = meta["plan"]
        expected = len(plan.get("sample_ids") or [])
        predictions_path = run_dir / "predictions.jsonl"
        records = _read_jsonl(predictions_path)
        done = len(records)
        scored = (run_dir / "scored" / "metrics.json").exists()
        if scored:
            status = "completed"
        elif done >= expected and expected:
            status = "scored_pending"
        elif done:
            status = "running"
        else:
            status = "starting"
        updated = _mtime(predictions_path) or meta.get("started_at")
        if status == "running" and updated:
            try:
                age = (
                    datetime.now(UTC)
                    - datetime.fromisoformat(updated.replace("Z", "+00:00"))
                ).total_seconds()
                if age > 300:
                    status = "stalled"
            except ValueError:
                pass
        latencies = [
            row.get("latency_ms")
            for row in records
            if isinstance(row.get("latency_ms"), (int, float))
        ]
        rows.append(
            {
                "run_id": plan.get("run_id") or run_dir.name,
                "model_id": plan.get("model_id"),
                "split": plan.get("split"),
                "purpose": plan.get("purpose"),
                "status": status,
                "done": done,
                "expected": expected,
                "progress": (done / expected) if expected else 0.0,
                "errors": sum(1 for row in records if row.get("status") != "ok"),
                "p50_ms": statistics.median(latencies) if latencies else None,
                "started_at": meta.get("started_at"),
                "updated_at": updated,
                "source": run_dir.relative_to(root).as_posix(),
            }
        )
    return sorted(rows, key=lambda row: row.get("updated_at") or "", reverse=True)


def live_monitor(settings: Settings) -> dict:
    root = settings.project_root
    evaluations = _evaluation_live(root)
    training = _training_runs(root)
    with reader(settings.db_path) as connection:
        queue_active = connection.execute(
            "SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')"
        ).fetchone()[0]
    return {
        "generated_at": _now(),
        "gpu": _gpu_rows(),
        "evaluations": evaluations,
        "training": training,
        "queue_active": queue_active,
        "active_evaluations": sum(
            1 for row in evaluations if row["status"] in {"running", "starting"}
        ),
        "active_training": sum(1 for row in training if row["status"] == "running"),
    }

RUN_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
MAX_DETAIL_LIMIT = 200


def _run_dir(root: Path, run_id: str) -> Path:
    if not RUN_ID_RE.fullmatch(run_id):
        raise ValueError("invalid run_id")
    base = (root / "results" / "runs").resolve()
    path = (base / run_id).resolve()
    if not path.is_relative_to(base) or not path.is_dir():
        raise FileNotFoundError(f"run not found: {run_id}")
    return path


def _run_data_root(root: Path, plan: dict) -> Path:
    """Resolve a run's data root, sandboxed to the project's ``data/`` tree."""
    base = (root / "data").resolve()
    raw = plan.get("data_root")
    path = Path(raw) if raw else base
    if not path.is_absolute():
        path = root / path
    path = path.resolve()
    if not path.is_relative_to(base):
        raise ValueError("run data_root escapes the project data directory")
    return path


def _manifest_by_id(data_root: Path, split: str) -> dict[str, dict]:
    rows = _read_jsonl(data_root / "manifests" / f"{split}.jsonl")
    return {row["sample_id"]: row for row in rows if row.get("sample_id")}


def _sample_rows(
    *, run_id: str, split: str, sample_ids: list[str], manifest: dict[str, dict],
    predictions: dict[str, dict], sample_metrics: dict[str, dict],
) -> list[dict]:
    rows = []
    for sample_id in sample_ids:
        meta = manifest.get(sample_id, {})
        pred = predictions.get(sample_id, {})
        metric = sample_metrics.get(sample_id, {})
        rows.append(
            {
                "sample_id": sample_id,
                "image_url": f"/api/v1/experiments/runs/{run_id}/samples/{sample_id}/image",
                "gold": meta.get("latex_target", ""),
                "latex_raw": meta.get("latex_raw", ""),
                "tags": meta.get("tags") or [],
                "token_count": meta.get("token_count"),
                "writer_id": meta.get("writer_id"),
                "width": meta.get("width"),
                "height": meta.get("height"),
                "status": pred.get("status", "missing"),
                "raw_output": pred.get("raw_output", ""),
                "latex_pred": pred.get("latex_pred", ""),
                "error_code": pred.get("error_code"),
                "norm_match": bool(metric.get("norm_match")),
                "raw_match": bool(metric.get("raw_match")),
                "symbol_edits": metric.get("symbol_edits"),
                "target_tokens": metric.get("target_tokens"),
                "renderable": metric.get("renderable"),
            }
        )
    return rows


def run_detail(
    settings: Settings,
    run_id: str,
    *,
    errors_only: bool = False,
    tag: str | None = None,
    writer: str | None = None,
    query: str | None = None,
    offset: int = 0,
    limit: int = 25,
) -> dict:
    """Read one scored run, join manifest/predictions/metrics, and page samples."""
    root = settings.project_root
    run_dir = _run_dir(root, run_id)
    meta = _read_json(run_dir / "run_meta.json")
    metrics = _read_json(run_dir / "scored" / "metrics.json")
    if not meta or not metrics:
        raise FileNotFoundError(f"run is not scored: {run_id}")
    plan = meta.get("plan") or {}
    split = plan.get("split") or metrics.get("split")
    if not split:
        raise ValueError("run has no split")
    data_root = _run_data_root(root, plan)
    manifest = _manifest_by_id(data_root, split)
    predictions = {
        row.get("sample_id"): row
        for row in _read_jsonl(run_dir / "predictions.jsonl")
        if row.get("sample_id")
    }
    sample_metrics = {
        row.get("sample_id"): row
        for row in _read_jsonl(run_dir / "scored" / "sample_metrics.jsonl")
        if row.get("sample_id")
    }
    sample_ids = plan.get("sample_ids") or sorted(manifest)
    rows = _sample_rows(
        run_id=run_id,
        split=split,
        sample_ids=sample_ids,
        manifest=manifest,
        predictions=predictions,
        sample_metrics=sample_metrics,
    )

    all_errors = [row for row in rows if not row["norm_match"]]
    status_counts: dict[str, int] = {}
    for row in rows:
        status = str(row.get("status") or "missing")
        status_counts[status] = status_counts.get(status, 0) + 1

    tag_stats = []
    tags = sorted({tag_name for row in rows for tag_name in row["tags"]})
    for tag_name in tags:
        group = [row for row in rows if tag_name in row["tags"]]
        correct = sum(1 for row in group if row["norm_match"])
        tag_stats.append(
            {
                "tag": tag_name,
                "n": len(group),
                "correct": correct,
                "errors": len(group) - correct,
                "norm_em": correct / len(group) if group else 0.0,
                "failure": sum(1 for row in group if row["status"] != "ok"),
            }
        )
    tag_stats.sort(key=lambda item: (-item["errors"], -item["n"]))

    writer_stats = []
    writers = sorted({row["writer_id"] for row in rows if row.get("writer_id")})
    for writer_id in writers:
        group = [row for row in rows if row.get("writer_id") == writer_id]
        correct = sum(1 for row in group if row["norm_match"])
        writer_stats.append(
            {
                "writer_id": writer_id,
                "n": len(group),
                "correct": correct,
                "errors": len(group) - correct,
                "norm_em": correct / len(group) if group else 0.0,
            }
        )

    selected = list(rows)
    if errors_only:
        selected = [row for row in selected if not row["norm_match"]]
    if tag:
        selected = [row for row in selected if tag in row["tags"]]
    if writer:
        selected = [row for row in selected if row.get("writer_id") == writer]
    if query:
        needle = query.strip().lower()
        selected = [
            row
            for row in selected
            if needle in row["sample_id"].lower()
            or needle in row["gold"].lower()
            or needle in row["latex_pred"].lower()
        ]

    total = len(rows)
    filtered_total = len(selected)
    offset = max(0, min(int(offset), filtered_total))
    limit = max(1, min(int(limit), MAX_DETAIL_LIMIT))
    page = selected[offset:offset + limit]

    bad_cases = sorted(
        all_errors,
        key=lambda row: (
            -(float(row["symbol_edits"]) if isinstance(row["symbol_edits"], (int, float)) else 0.0),
            row["sample_id"],
        ),
    )[:12]

    available_runs = []
    for candidate in _metrics_runs(root):
        if candidate.get("split") == split and candidate.get("purpose") == plan.get("purpose"):
            available_runs.append(
                {
                    "run_id": candidate.get("run_id"),
                    "model_id": candidate.get("model_id"),
                    "split": candidate.get("split"),
                    "purpose": candidate.get("purpose"),
                    "norm_em": candidate.get("norm_em"),
                }
            )
    available_runs.sort(key=lambda item: item.get("run_id") or "")
    model_id = plan.get("model_id") or metrics.get("model_id")

    return {
        "run": {
            "run_id": run_id,
            "model_id": model_id,
            "split": split,
            "purpose": plan.get("purpose"),
            "model_revision": plan.get("model_revision") or metrics.get("model_revision"),
            "metrics": metrics,
            "official": _official_result(root, model_id, split),
            "source": run_dir.relative_to(root).as_posix(),
            "updated_at": _mtime(run_dir / "scored" / "metrics.json"),
        },
        "summary": {
            "samples": total,
            "correct": total - len(all_errors),
            "errors": len(all_errors),
            "failure": sum(1 for row in rows if row["status"] != "ok"),
            "failure_rate": sum(1 for row in rows if row["status"] != "ok") / total if total else 0.0,
            "status_counts": status_counts,
            "tag_stats": tag_stats,
            "writer_stats": writer_stats,
            "analysis": {
                "error_rate": len(all_errors) / total if total else 0.0,
                "top_tags": tag_stats[:3],
                "top_writers": sorted(writer_stats, key=lambda item: (-item["errors"], item["writer_id"]))[:3],
            },
        },
        "bad_cases": bad_cases,
        "bad_case_count": len(all_errors),
        "samples": page,
        "available_runs": available_runs,
        "pagination": {
            "total": total,
            "filtered": filtered_total,
            "offset": offset,
            "limit": limit,
            "errors_only": errors_only,
            "tag": tag,
            "writer": writer,
            "q": query,
        },
    }


def sample_image(settings: Settings, run_id: str, sample_id: str) -> Path:
    """Resolve a scored run's manifest image with the data-root sandbox."""
    root = settings.project_root
    run_dir = _run_dir(root, run_id)
    meta = _read_json(run_dir / "run_meta.json")
    plan = (meta or {}).get("plan") or {}
    split = plan.get("split")
    if not split:
        raise ValueError("run has no split")
    data_root = _run_data_root(root, plan)
    manifest = _manifest_by_id(data_root, split)
    row = manifest.get(sample_id)
    if not row or not row.get("image_path"):
        raise FileNotFoundError(f"sample not found: {sample_id}")
    path = safe_path(data_root, row["image_path"])
    if not path.is_file():
        raise FileNotFoundError(f"image not found: {sample_id}")
    return path
