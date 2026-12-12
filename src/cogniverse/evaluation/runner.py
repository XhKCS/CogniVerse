"""Run registered models on a frozen manifest and score their predictions."""

import argparse
import fcntl
import json
import math
import os
import platform
import re
import signal
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, replace
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from time import perf_counter

from cogniverse.common.files import (
    json_line,
    read_jsonl,
    sha256_file,
    write_json,
    write_jsonl,
)
from cogniverse.common.latex import NORMALIZER_VERSION, SCORING_NORMALIZER_VERSION, analyze_latex
from cogniverse.common.schemas import (
    MODEL_IDS,
    SPLITS,
    FormulaRecognizer,
    InferenceOptions,
    Prediction,
    RecognitionResult,
    Sample,
)
from cogniverse.data.manifest import frozen_manifest, load_image
from cogniverse.evaluation.metrics import (
    render_batch,
    render_inputs,
    score_samples,
    validate_predictions,
)


def select_samples(
    samples: list[Sample], ids: list[str] | None, limit: int | None
) -> list[Sample]:
    if ids is not None:
        index = {row.sample_id: row for row in samples}
        if len(ids) != len(set(ids)) or set(ids) - index.keys():
            raise ValueError("Unknown or duplicate selected sample ID")
        return [index[sid] for sid in ids]
    return samples if limit is None else samples[:limit]


def metadata(out: Path) -> dict:
    return json.loads((out / "run_meta.json").read_text())


def restore_record_boundary(path: Path) -> None:
    """Keep complete records and archive a partial trailing write before resume."""
    if not path.exists():
        return
    with path.open("rb+") as file:
        raw = file.read()
        if not raw or raw.endswith(b"\n"):
            return
        offset = raw.rfind(b"\n") + 1
        tail = raw[offset:]
        try:
            json.loads(tail)
        except (UnicodeError, json.JSONDecodeError):
            diagnostic = (
                path.parent / f"interrupted-tail-{sha256(tail).hexdigest()[:16]}.bin"
            )
            diagnostic.write_bytes(tail)
            file.truncate(offset)
        else:
            file.write(b"\n")
        file.flush()
        os.fsync(file.fileno())


def source_signature() -> str:
    root = Path(__file__).resolve().parents[1]
    parts = [
        f"{p.relative_to(root)}:{sha256_file(p)}" for p in sorted(root.rglob("*.py"))
    ]
    return sha256("\n".join(parts).encode()).hexdigest()


@contextmanager
def deadline(seconds: float) -> Iterator[None]:
    def stop(signum, frame):
        raise TimeoutError("Sample exceeded the inference deadline")

    previous = signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def predict_one(
    adapter: FormulaRecognizer,
    options: InferenceOptions,
    row: Sample,
    root: Path,
    plan: dict,
) -> Prediction:
    start = perf_counter()
    stage = "image"
    try:
        with deadline(options.timeout_s):
            image = load_image(root, row)
            stage = "model"
            output = adapter.recognize(image, options=options)
            if (
                output.model_id != options.model_id
                or output.model_revision != plan["model_revision"]
            ):
                raise ValueError("Adapter returned an incompatible model identity")
            analysis = analyze_latex(output.raw_output)
            output = replace(output, latex_pred=analysis.latex)
            if output.status == "ok" and analysis.error:
                output = replace(output, status="invalid", error_code=analysis.error)
            if perf_counter() - start > options.timeout_s:
                output = replace(output, status="timeout", error_code="TIMEOUT")
    except Exception as exc:  # noqa: BLE001 - record failures at the per-sample adapter boundary
        status, code = "error", "INTERNAL_ERROR"
        if isinstance(exc, TimeoutError):
            status, code = "timeout", "TIMEOUT"
        elif stage == "image":
            status, code = "invalid", "INVALID_IMAGE"
        elif exc.__class__.__name__ == "OutOfMemoryError":
            code = "CUDA_OOM"
        output = RecognitionResult(
            options.model_id,
            plan["model_revision"],
            status,
            "",
            error_code=code,
            error_message=str(exc)[:1024],
        )
    return Prediction(
        run_id=plan["run_id"],
        sample_id=row.sample_id,
        split=row.split,
        **(asdict(output) | {"latency_ms": (perf_counter() - start) * 1000}),
    )


def run_predictions(args: argparse.Namespace) -> None:
    import torch

    from cogniverse.models.registry import build_recognizer

    if not math.isfinite(args.timeout) or args.timeout <= 0 or args.warmup < 0:
        raise ValueError("timeout must be positive and warmup must be non-negative")
    if args.limit is not None and args.limit < 1:
        raise ValueError("--limit must be positive")
    if args.purpose == "smoke" and args.split not in {"train", "val", "photo_dev"}:
        raise ValueError("Only train, val and photo_dev are available to a smoke run")
    if args.purpose == "frozen_eval" and (
        args.limit is not None or args.sample_id is not None
    ):
        raise ValueError("Frozen evaluations require the complete split")

    fp, path, all_samples = frozen_manifest(args.data_root, args.split)
    samples = select_samples(all_samples, args.sample_id, args.limit)
    if not samples:
        raise ValueError("The selected manifest is empty")
    if args.device.startswith("cuda") and torch.cuda.device_count() != 1:
        raise ValueError("Expose one CUDA device with CUDA_VISIBLE_DEVICES")
    torch.set_num_threads(2)
    torch.manual_seed(args.seed)
    cli = sys.argv.copy()
    output = args.output
    run_id = output.name
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", run_id):
        raise ValueError("Use an alphanumeric run ID")
    model, artifacts = build_recognizer(
        args.model, args.config, args.artifact, args.adapter, args.device
    )
    versions = {}
    for package in (
        "torch",
        "torchvision",
        "pytorch-lightning",
        "transformers",
        "peft",
        "llamafactory",
        "Pillow",
    ):
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            continue
    plan = {
        "run_id": run_id,
        "model_id": args.model,
        "model_revision": model.health().model_revision,
        "dataset_sha256": fp["sha256"],
        "manifest_sha256": sha256_file(path),
        # Scoring normalizer; data preparation/display still uses latex-v1.
        "normalizer": SCORING_NORMALIZER_VERSION,
        "split": args.split,
        "purpose": args.purpose,
        "sample_ids": [row.sample_id for row in samples],
        "model": artifacts,
        "seed": args.seed,
        "timeout_s": args.timeout,
        "warmup": args.warmup,
        "data_root": str(args.data_root.resolve()),
        "device": args.device,
        "versions": versions,
        "python": platform.python_version(),
        "torch_cuda_runtime": torch.version.cuda,
        "cuda_visible_devices": os.getenv("CUDA_VISIBLE_DEVICES"),
        "code_sha256": source_signature(),
        "git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
    }
    if args.device.startswith("cuda"):
        plan["gpu_name"] = torch.cuda.get_device_name(args.device)
        plan["compute_capability"] = list(torch.cuda.get_device_capability(args.device))
    if not args.resume:
        output.mkdir(parents=True, exist_ok=False)
    elif not output.is_dir():
        raise FileNotFoundError(f"No run to resume: {output}")
    with (output / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        predictions = output / "predictions.jsonl"
        if args.resume:
            if metadata(output)["plan"] != plan:
                raise ValueError("Resume plan differs from the original run")
            restore_record_boundary(predictions)
        else:
            write_json(
                output / "run_meta.json",
                {
                    "plan": plan,
                    "started_at": datetime.now(UTC).isoformat(),
                    "command": cli,
                },
            )
            predictions.touch(exist_ok=False)
        previous = (
            validate_predictions(read_jsonl(predictions), samples, plan)
            if predictions.exists()
            else {}
        )
        if len(previous) == len(samples):
            print(
                f"{run_id}: complete, {len(previous)}/{len(samples)} retained; no inference"
            )
            return
        options = InferenceOptions(args.model, args.purpose, args.timeout)
        try:
            start = perf_counter()
            model.load()
            load_s = perf_counter() - start
            meta = metadata(output)
            if "initial_load_s" not in meta:
                temp = output / ".run_meta.json.tmp"
                write_json(temp, meta | {"initial_load_s": load_s})
                temp.replace(output / "run_meta.json")
            for row in samples[: args.warmup]:
                outcome = predict_one(model, options, row, args.data_root, plan)
                if outcome.status in {"timeout", "error"}:
                    print(
                        f"Warm-up {row.sample_id}: {outcome.error_code}",
                        file=sys.stderr,
                    )
            with predictions.open("a", encoding="utf-8", newline="\n") as file:
                for row in samples:
                    if row.sample_id in previous:
                        continue
                    outcome = predict_one(model, options, row, args.data_root, plan)
                    file.write(json_line(asdict(outcome)))
                    file.flush()
                    os.fsync(file.fileno())
        finally:
            model.unload()
        completed = validate_predictions(read_jsonl(predictions), samples, plan)
        if len(completed) != len(samples):
            raise ValueError("Run submitted incomplete sample coverage")
        print(
            f"{run_id}: {len(completed)}/{len(samples)} recorded; {len(previous)} retained"
        )


def score_run(args: argparse.Namespace) -> None:
    with (args.run / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        plan = metadata(args.run)["plan"]
        root = args.data_root or Path(plan["data_root"])
        fp, manifest, candidates = frozen_manifest(root, plan["split"])
        if (
            fp["sha256"] != plan["dataset_sha256"]
            or sha256_file(manifest) != plan["manifest_sha256"]
            or plan["normalizer"] not in {NORMALIZER_VERSION, SCORING_NORMALIZER_VERSION}
        ):
            raise ValueError(
                "Run references a different frozen dataset or normalization version"
            )
        samples = select_samples(candidates, plan["sample_ids"], None)
        predictions = validate_predictions(
            read_jsonl(args.run / "predictions.jsonl"), samples, plan
        )
        if len(predictions) != len(samples) and not args.fill_missing:
            raise ValueError(f"Missing predictions: {len(samples) - len(predictions)}")
        rendered, version_info = render_batch(args.node, render_inputs(predictions))
        summary, rows = score_samples(
            samples, predictions, rendered, fill_missing=args.fill_missing
        )
        summary |= {
            "run_id": plan["run_id"],
            "model_id": plan["model_id"],
            "model_revision": plan["model_revision"],
            "split": plan["split"],
            "purpose": plan["purpose"],
            "dataset_sha256": fp["sha256"],
            "predictions_sha256": sha256_file(args.run / "predictions.jsonl"),
            "renderer": version_info,
        }
        args.output.mkdir(parents=True, exist_ok=False)
        write_jsonl(args.output / "sample_metrics.jsonl", rows)
        write_json(args.output / "metrics.json", summary)
        print(json.dumps(summary, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    run = commands.add_parser(
        "run", help="Run inference for a full split, a smoke subset, or a single ID."
    )
    run.add_argument("--model", choices=MODEL_IDS, required=True)
    run.add_argument(
        "--artifact",
        type=Path,
        required=True,
        help="Trusted local BTTR checkpoint or Qwen snapshot.",
    )
    run.add_argument("--adapter", type=Path)
    run.add_argument("--config", type=Path, required=True)
    run.add_argument("--data-root", type=Path, default=Path("data"))
    run.add_argument("--split", choices=SPLITS, required=True)
    run.add_argument("--sample-id", action="append")
    run.add_argument("--limit", type=int)
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--device", choices=("cpu", "cuda:0"), required=True)
    run.add_argument("--purpose", choices=("smoke", "frozen_eval"), default="smoke")
    run.add_argument("--seed", type=int, default=42)
    run.add_argument("--timeout", type=float, default=120)
    run.add_argument("--warmup", type=int, default=0)
    run.add_argument("--resume", action="store_true")
    run.set_defaults(handler=run_predictions)
    score = commands.add_parser(
        "score", help="Join predictions to labels, render and calculate metrics."
    )
    score.add_argument("--run", type=Path, required=True)
    score.add_argument("--output", type=Path, required=True)
    score.add_argument("--data-root", type=Path)
    score.add_argument("--node", default=os.getenv("CV_NODE", "node"))
    score.add_argument("--fill-missing", action="store_true")
    score.set_defaults(handler=score_run)
    args = parser.parse_args()
    if getattr(args, "limit", None) is not None and args.sample_id is not None:
        parser.error("Use --limit or --sample-id")
    args.handler(args)


if __name__ == "__main__":
    main()
