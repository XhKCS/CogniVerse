"""Read-only experiment index and live monitor for the local dashboard."""

from __future__ import annotations

import json
import statistics
import subprocess
from datetime import UTC, datetime
from pathlib import Path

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
