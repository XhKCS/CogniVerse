"""Train the pinned BTTR model on frozen internal manifests with Lightning 2.

Examples
--------
Forward/backward smoke on one real batch::

    CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR \
      envs/cv-bttr/.venv/bin/python -m cogniverse.training.bttr_train \
      --config configs/bttr.yaml --device cuda:0 --output .cache/phase2/smoke \
      --max-epochs 1 --limit-train-batches 1 --limit-val-batches 1

Deterministic 48-sample overfit::

    ... --output .cache/phase2/overfit --subset-train 48 --subset-val 16 \
        --max-epochs 200 --max-steps 300 --early-stopping false

Resume the same run (continuation, not a new run)::

    ... --output .cache/phase2/overfit --resume --max-steps 500

The trainer always writes ``checkpoints/last.ckpt`` for recovery and
``checkpoints/best-*.ckpt`` selected by internal-val ``val_norm_em``.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytorch_lightning as pl
import torch
import yaml
from bttr.datamodule.datamodule import vocab
from pytorch_lightning.callbacks import (
    Callback,
    EarlyStopping,
    LearningRateMonitor,
    ModelCheckpoint,
    Timer,
)
from pytorch_lightning.loggers import CSVLogger
from torch.utils.data import DataLoader

from cogniverse.common.files import read_jsonl, sha256_file, write_json, write_jsonl
from cogniverse.common.latex import NORMALIZER_VERSION
from cogniverse.data.manifest import frozen_manifest
from cogniverse.evaluation.runner import source_signature
from cogniverse.training.bttr_batching import stratified_subset
from cogniverse.training.bttr_data import (
    BTTRBatchSampler,
    BTTRDataset,
    collate_bttr,
    dataset_dims,
    oversize_rows,
    target_tokens,
    verify_manifest_images,
)
from cogniverse.training.bttr_module import CogniVerseBTTR

BTTR_COMMIT = "43cabd43a3447ed62900182826325bd8810b9238"
EXPECTED_FINGERPRINT = (
    "d0def5f1d2a0deb8fd87acc35fc94ab7076ac1d914cf49a33fae278b229e04ae"
)
PROJECT_ROOT = Path(__file__).resolve().parents[3]
UPSTREAM = PROJECT_ROOT / "third_party/BTTR"


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def json_scalar(value: Any) -> Any:
    """Map non-finite floats to null so evidence files stay valid JSON."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def project_git_head() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(PROJECT_ROOT), "rev-parse", "HEAD"], text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def upstream_state() -> dict[str, str]:
    commit = subprocess.check_output(
        ["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"], text=True
    ).strip()
    dirty = subprocess.check_output(
        ["git", "-C", str(UPSTREAM), "status", "--porcelain"], text=True
    )
    if commit != BTTR_COMMIT:
        raise ValueError(f"BTTR checkout is {commit}, expected {BTTR_COMMIT}")
    if dirty.strip():
        raise ValueError("BTTR checkout has local modifications")
    return {
        "commit": commit,
        "dictionary_sha256": sha256_file(UPSTREAM / "bttr/datamodule/dictionary.txt"),
    }


def configure_threads() -> None:
    torch.set_num_threads(2)
    os.environ.setdefault("OMP_NUM_THREADS", "2")


class RunState:
    def __init__(self) -> None:
        self.started = time.perf_counter()
        self.step_times: list[float] = []
        self.validation_times: list[float] = []
        self.last_step: float | None = None
        self.steps = 0
        self.samples = 0
        self.epochs: list[dict[str, Any]] = []
        self.step_records: list[dict[str, Any]] = []
        self.epoch_loss_sum = 0.0
        self.epoch_loss_samples = 0

    def reset_epoch(self) -> None:
        self.epoch_loss_sum = 0.0
        self.epoch_loss_samples = 0


class ResourceMonitor(Callback):
    """Record step/validation timings, throughput and peak GPU memory."""

    def __init__(self, state: RunState, log_every: int = 50, *, cuda: bool) -> None:
        self.state = state
        self.log_every = max(1, log_every)
        self.cuda = cuda

    def on_train_start(self, trainer, pl_module) -> None:
        if self.cuda:
            torch.cuda.reset_peak_memory_stats()

    def on_train_epoch_start(self, trainer, pl_module) -> None:
        self.state.reset_epoch()

    def on_train_batch_start(self, trainer, pl_module, batch, batch_idx) -> None:
        self.state.last_step = time.perf_counter()

    def on_train_batch_end(self, trainer, pl_module, outputs, batch, batch_idx) -> None:
        if self.state.last_step is None:
            return
        elapsed = time.perf_counter() - self.state.last_step
        self.state.last_step = None
        self.state.step_times.append(elapsed)
        self.state.steps += 1
        self.state.samples += len(batch)
        value = outputs.get("loss") if isinstance(outputs, dict) else outputs
        try:
            loss = (
                float(value.detach().float().cpu())
                if hasattr(value, "detach")
                else float(value)
            )
        except (TypeError, ValueError):
            loss = float("nan")
        # Lightning scales the loss passed to on_train_batch_end by
        # 1/accumulate_grad_batches; log and record the unscaled value.
        accumulation = getattr(trainer, "accumulate_grad_batches", 1)
        if isinstance(accumulation, int) and accumulation > 1:
            loss *= accumulation
        self.state.epoch_loss_sum += loss * len(batch)
        self.state.epoch_loss_samples += len(batch)
        batch_ids = getattr(batch, "img_bases", [])
        self.state.step_records.append(
            {
                "epoch": int(trainer.current_epoch),
                "step": int(trainer.global_step),
                "batch_size": len(batch),
                "batch_sha256": sha256("|".join(batch_ids).encode()).hexdigest()[:16],
                "loss": loss,
                "time_s": round(elapsed, 4),
            }
        )
        if self.state.steps % self.log_every == 0:
            recent = self.state.step_times[-self.log_every :]
            rate = self.state.samples / max(1e-9, sum(self.state.step_times))
            print(
                f"[step {trainer.global_step}] "
                f"{sum(recent) / len(recent):.3f}s/step, {rate:.1f} samples/s",
                flush=True,
            )

    def on_validation_start(self, trainer, pl_module) -> None:
        self.state.last_step = time.perf_counter()

    def on_validation_end(self, trainer, pl_module) -> None:
        if trainer.sanity_checking or self.state.last_step is None:
            return
        self.state.validation_times.append(time.perf_counter() - self.state.last_step)
        self.state.last_step = None

    def on_validation_epoch_end(self, trainer, pl_module) -> None:
        metrics = trainer.callback_metrics
        epoch_train_loss = (
            self.state.epoch_loss_sum / self.state.epoch_loss_samples
            if self.state.epoch_loss_samples
            else float("nan")
        )
        record = {
            "epoch": int(trainer.current_epoch),
            "global_step": int(trainer.global_step),
            "train_loss": epoch_train_loss,
            "val_loss": float(metrics.get("val_loss", float("nan"))),
            "val_norm_em": float(metrics.get("val_norm_em", float("nan"))),
            "val_exp_rate": float(metrics.get("val_exp_rate", float("nan"))),
            "val_decode_capped": float(metrics.get("val_decode_capped", float("nan"))),
            "elapsed_s": round(time.perf_counter() - self.state.started, 3),
        }
        self.state.epochs.append(record)
        lr = next(
            (value for key, value in metrics.items() if key.startswith("lr")), None
        )
        print(
            "[epoch {epoch}] train_loss={train_loss:.4f} val_loss={val_loss:.4f} "
            "val_norm_em={val_norm_em:.4f} val_exp_rate={val_exp_rate:.4f} "
            "capped={val_decode_capped:.4f} lr={lr} elapsed={elapsed_s:.1f}s".format(
                lr=f"{float(lr):.6g}" if lr is not None else "n/a", **record
            ),
            flush=True,
        )

    def on_train_end(self, trainer, pl_module) -> None:
        if self.cuda:
            print(
                f"[gpu] peak allocated={torch.cuda.max_memory_allocated() / 2**20:.1f} MiB "
                f"reserved={torch.cuda.max_memory_reserved() / 2**20:.1f} MiB",
                flush=True,
            )


def load_config(path: Path) -> dict[str, Any]:
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or not isinstance(config.get("model"), dict):
        raise TypeError("configs/bttr.yaml must contain a model mapping")
    for key in ("beam_size", "max_len", "alpha"):
        if key not in config["model"]:
            raise ValueError(f"model.{key} is required by the inference adapter")
    return config


def model_config(config: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "d_model",
        "growth_rate",
        "num_layers",
        "nhead",
        "num_decoder_layers",
        "dim_feedforward",
        "dropout",
        "beam_size",
        "max_len",
        "alpha",
        "learning_rate",
        "patience",
    )
    missing = [key for key in keys if key not in config["model"]]
    if missing:
        raise ValueError(f"Missing model keys: {missing}")
    return {key: config["model"][key] for key in keys}


def check_oov(samples, name: str) -> int:
    missing = 0
    for row in samples:
        unknown = [
            token for token in row.latex_raw.split() if token not in vocab.word2idx
        ]
        if unknown:
            missing += len(unknown)
            raise ValueError(f"{name} {row.sample_id} has OOV tokens: {unknown[:5]}")
    return missing


def subset_indices(
    samples,
    count: int | None,
    seed: int,
    extra_ids: list[str],
    label: str,
    *,
    extras_only: bool = False,
):
    if extras_only:
        selected = []
    elif count is None:
        selected = list(range(len(samples)))
    else:
        selected = stratified_subset(
            [row.token_count for row in samples], count, seed=seed
        )
    index = {row.sample_id: i for i, row in enumerate(samples)}
    for sample_id in extra_ids:
        if sample_id not in index:
            raise ValueError(f"{label}: unknown sample ID {sample_id}")
        if index[sample_id] not in selected:
            selected.append(index[sample_id])
    if not selected:
        raise ValueError(f"{label}: selection is empty")
    return sorted(set(selected))


def resume_checkpoint(out: Path, explicit: Path | None) -> Path | None:
    if explicit is not None:
        if not explicit.is_file():
            raise FileNotFoundError(f"No checkpoint at {explicit}")
        return explicit
    candidate = out / "checkpoints/last.ckpt"
    if not candidate.is_file():
        raise FileNotFoundError(f"No last checkpoint to resume: {candidate}")
    return candidate


def checkpoint_state(path: Path) -> dict[str, Any]:
    checkpoint = torch.load(path, map_location="cpu", weights_only=False)
    return {
        "epoch": checkpoint.get("epoch"),
        "global_step": checkpoint.get("global_step"),
        "has_optimizer": "optimizer_states" in checkpoint,
        "has_scheduler": "lr_schedulers" in checkpoint,
        "hyper_parameters": sorted(checkpoint.get("hyper_parameters", {})),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/bttr.yaml"))
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda:0"), default="cuda:0")
    parser.add_argument("--max-epochs", type=int)
    parser.add_argument("--max-steps", type=int, default=-1)
    parser.add_argument("--max-time-s", type=float)
    parser.add_argument("--batch-size", type=int, help="Max samples per packed batch")
    parser.add_argument("--grad-accum", type=int)
    parser.add_argument("--max-padded-pixels", type=int)
    parser.add_argument("--num-workers", type=int)
    parser.add_argument("--limit-train-batches", type=int)
    parser.add_argument("--limit-val-batches", type=int)
    parser.add_argument("--subset-train", type=int)
    parser.add_argument("--subset-val", type=int)
    parser.add_argument("--include-id", action="append", default=[])
    parser.add_argument(
        "--train-sample-id",
        action="append",
        default=[],
        help="Restrict training to these IDs when --subset-train is absent.",
    )
    parser.add_argument("--val-sample-id", action="append", default=[])
    parser.add_argument("--seed", type=int)
    parser.add_argument("--precision", choices=("32", "bf16-mixed", "16-mixed"))
    parser.add_argument("--val-every", type=int)
    parser.add_argument("--val-beam-size", type=int)
    parser.add_argument("--val-max-len", type=int)
    parser.add_argument("--monitor")
    parser.add_argument("--scheduler-patience", type=int)
    parser.add_argument("--early-stopping", choices=("true", "false"))
    parser.add_argument("--early-stopping-patience", type=int)
    parser.add_argument("--log-every-n-steps", type=int)
    parser.add_argument("--verify-images", choices=("true", "false"))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--resume-from", type=Path)
    parser.add_argument("--allow-config-change", action="store_true")
    args = parser.parse_args()

    configure_threads()
    config = load_config(args.config)
    training_cfg = config.get("training", {})
    seed = args.seed if args.seed is not None else int(training_cfg.get("seed", 42))
    device = args.device
    cuda = device.startswith("cuda")
    if cuda and (not torch.cuda.is_available() or torch.cuda.device_count() != 1):
        raise ValueError("Expose exactly one GPU via CUDA_VISIBLE_DEVICES")

    data_root = args.data_root
    fp, train_path, train_all = frozen_manifest(data_root, "train")
    vfp, val_path, val_all = frozen_manifest(data_root, "val")
    if fp["sha256"] != EXPECTED_FINGERPRINT or vfp["sha256"] != EXPECTED_FINGERPRINT:
        raise ValueError(
            f"Dataset fingerprint is {fp['sha256']}, expected {EXPECTED_FINGERPRINT}"
        )
    if fp != vfp:
        raise ValueError("Train and val resolve to different frozen dataset metadata")

    if args.subset_train is None and args.train_sample_id:
        mode_train = subset_indices(
            train_all,
            None,
            seed,
            args.train_sample_id,
            "train",
            extras_only=True,
        )
    else:
        mode_train = subset_indices(
            train_all,
            args.subset_train,
            seed,
            [*args.include_id, *args.train_sample_id],
            "train",
        )
    if args.subset_val is None and args.val_sample_id:
        val_mode = subset_indices(
            val_all, None, seed + 1, args.val_sample_id, "val", extras_only=True
        )
    else:
        val_mode = subset_indices(
            val_all, args.subset_val, seed + 1, args.val_sample_id, "val"
        )

    train_samples = [train_all[i] for i in mode_train]
    val_samples = [val_all[i] for i in val_mode]

    oov_train = check_oov(train_samples, "train")
    oov_val = check_oov(val_samples, "val")
    verify_images = (
        args.verify_images == "true"
        if args.verify_images is not None
        else bool(training_cfg.get("verify_images", True))
    )
    if verify_images:
        started = time.perf_counter()
        checked = verify_manifest_images(data_root, train_samples)
        checked += verify_manifest_images(data_root, val_samples)
        print(
            f"[data] verified {checked} image SHA256 values in {time.perf_counter() - started:.1f}s"
        )

    upstream = upstream_state()
    model_cfg = model_config(config)

    batch_size = args.batch_size or int(training_cfg.get("batch_size", 8))
    grad_accum = args.grad_accum or int(training_cfg.get("grad_accum", 4))
    max_padded = args.max_padded_pixels or int(
        training_cfg.get("max_padded_pixels", 1_500_000)
    )
    num_workers = (
        args.num_workers
        if args.num_workers is not None
        else int(training_cfg.get("num_workers", 4))
    )
    max_epochs = args.max_epochs or int(training_cfg.get("max_epochs", 30))
    val_every = args.val_every or int(training_cfg.get("val_every_n_epochs", 1))
    val_beam = args.val_beam_size or int(
        training_cfg.get("val_beam_size") or model_cfg["beam_size"]
    )
    val_max_len = args.val_max_len or int(
        training_cfg.get("val_max_len") or model_cfg["max_len"]
    )
    monitor = args.monitor or str(training_cfg.get("monitor", "val_norm_em"))
    early = (
        args.early_stopping == "true"
        if args.early_stopping is not None
        else bool(training_cfg.get("early_stopping", True))
    )
    early_patience = args.early_stopping_patience or int(
        training_cfg.get("early_stopping_patience", 20)
    )
    scheduler_patience = args.scheduler_patience or int(
        training_cfg.get(
            "scheduler_patience", max(1, model_cfg["patience"] // val_every)
        )
    )
    precision = args.precision or str(training_cfg.get("precision", "32"))
    log_every = args.log_every_n_steps or int(training_cfg.get("log_every_n_steps", 10))
    patience = early_patience

    out = args.output
    if args.resume:
        if not out.is_dir():
            raise FileNotFoundError(f"No run to resume: {out}")
        ckpt = resume_checkpoint(out, args.resume_from)
        previous = json.loads((out / "run_meta.json").read_text())
        prior_epochs = (
            json.loads((out / "summary.json").read_text()).get("epoch_metrics", [])
            if (out / "summary.json").exists()
            else []
        )
        prior_steps = (
            list(read_jsonl(out / "steps.jsonl"))
            if (out / "steps.jsonl").exists()
            else []
        )
        signature = previous.get("resume_signature", {})
        current_signature = {
            "dataset_sha256": fp["sha256"],
            "model": model_cfg,
            "batch_size": batch_size,
            "grad_accum": grad_accum,
            "max_padded_pixels": max_padded,
            "seed": seed,
            "monitor": monitor,
            "train_ids_sha256": sha256(
                json.dumps([train_all[i].sample_id for i in mode_train]).encode()
            ).hexdigest(),
            "val_ids_sha256": sha256(
                json.dumps([val_all[i].sample_id for i in val_mode]).encode()
            ).hexdigest(),
        }
        if signature != current_signature and not args.allow_config_change:
            raise ValueError("Resume configuration differs from the original run")
        with (out / "resume_log.jsonl").open("a", encoding="utf-8") as file:
            file.write(
                json.dumps(
                    {
                        "at": utc_now(),
                        "checkpoint": str(ckpt),
                        "state": checkpoint_state(ckpt),
                        "max_epochs": max_epochs,
                        "max_steps": args.max_steps,
                    }
                )
                + "\n"
            )
    else:
        if out.exists():
            raise FileExistsError(f"Output already exists: {out}")
        out.mkdir(parents=True)
        ckpt = None
        previous = None
        prior_epochs = []
        prior_steps = []

    selection = {
        "train_count": len(train_samples),
        "val_count": len(val_samples),
        "train_ids": [row.sample_id for row in train_samples],
        "val_ids": [row.sample_id for row in val_samples],
        "train_oversize": oversize_rows(train_samples),
        "val_oversize": oversize_rows(val_samples),
        "oov_train": oov_train,
        "oov_val": oov_val,
    }
    if not args.resume:
        write_json(out / "selection.json", selection)

    train_ds = BTTRDataset(data_root, train_samples, vocab, verify_hash=False)
    val_ds = BTTRDataset(data_root, val_samples, vocab, verify_hash=False)
    sampler = BTTRBatchSampler(
        dataset_dims(train_samples),
        seed=seed,
        max_batch_size=batch_size,
        max_padded_pixels=max_padded,
    )
    plan = sampler.plan
    batch_sizes = [len(batch) for batch in plan.batches]
    size_histogram: dict[str, int] = {}
    for size in batch_sizes:
        size_histogram[str(size)] = size_histogram.get(str(size), 0) + 1
    oversized = [
        {
            "sample_id": train_samples[index].sample_id,
            "width": train_samples[index].width,
            "height": train_samples[index].height,
            "pixels": train_samples[index].width * train_samples[index].height,
            "batch_size": len(next(b for b in plan.batches if index in b)),
        }
        for index in plan.oversized
    ]
    train_loader = DataLoader(
        train_ds,
        batch_sampler=sampler,
        collate_fn=collate_bttr,
        num_workers=num_workers,
        pin_memory=cuda,
    )
    val_loader = DataLoader(
        val_ds,
        batch_size=1,
        shuffle=False,
        collate_fn=collate_bttr,
        num_workers=num_workers,
        pin_memory=cuda,
    )

    module = CogniVerseBTTR(**model_cfg)
    module.targets = target_tokens(val_samples)
    module.monitor_metric = monitor
    module.scheduler_patience = scheduler_patience
    module.scheduler_frequency = val_every
    module.val_beam_size = val_beam
    module.val_max_len = val_max_len
    parameters = sum(parameter.numel() for parameter in module.parameters())

    resources = ResourceMonitor(RunState(), log_every=log_every, cuda=cuda)
    callbacks: list[Callback] = [
        ModelCheckpoint(
            dirpath=out / "checkpoints",
            filename="best-{epoch:03d}-{step:06d}",
            monitor=monitor,
            mode="max",
            save_top_k=1,
            save_last=True,
            auto_insert_metric_name=False,
        ),
        LearningRateMonitor(logging_interval="epoch"),
        resources,
    ]
    if early:
        callbacks.append(
            EarlyStopping(
                monitor=monitor,
                mode="max",
                patience=patience,
                strict=True,
                check_finite=True,
            )
        )
    if args.max_time_s is not None:
        if args.max_time_s <= 0:
            raise ValueError("--max-time-s must be positive")
        callbacks.append(
            Timer(
                duration=timedelta(seconds=args.max_time_s),
                interval="epoch",
                verbose=True,
            )
        )

    logger = CSVLogger(save_dir=str(out / "logs"), name="csv")
    run_state = resources.state
    trainer = pl.Trainer(
        accelerator="gpu" if cuda else "cpu",
        devices=1,
        max_epochs=max_epochs,
        max_steps=args.max_steps,
        limit_train_batches=args.limit_train_batches
        if args.limit_train_batches is not None
        else 1.0,
        limit_val_batches=args.limit_val_batches
        if args.limit_val_batches is not None
        else 1.0,
        num_sanity_val_steps=0,
        check_val_every_n_epoch=val_every,
        accumulate_grad_batches=grad_accum,
        precision=precision,
        logger=logger,
        callbacks=callbacks,
        enable_progress_bar=False,
        enable_model_summary=False,
        log_every_n_steps=log_every,
        use_distributed_sampler=False,
        default_root_dir=str(out),
    )

    if not args.resume:
        from importlib.metadata import PackageNotFoundError, version

        versions = {}
        for package in (
            "torch",
            "torchvision",
            "pytorch-lightning",
            "torchmetrics",
            "Pillow",
        ):
            try:
                versions[package] = version(package)
            except PackageNotFoundError:
                continue
        run_meta = {
            "run_id": out.name,
            "command": sys.argv,
            "started_at": utc_now(),
            "project_git_head": project_git_head(),
            "code_sha256": source_signature(),
            "upstream": upstream,
            "config_file": str(args.config.resolve()),
            "config_sha256": sha256_file(args.config),
            "model": model_cfg,
            "training": {
                "seed": seed,
                "batch_size": batch_size,
                "grad_accum": grad_accum,
                "effective_batch": round(
                    sum(batch_sizes) / len(batch_sizes) * grad_accum, 3
                ),
                "max_padded_pixels": max_padded,
                "max_epochs": max_epochs,
                "max_steps": args.max_steps,
                "val_every_n_epochs": val_every,
                "val_beam_size": val_beam,
                "val_max_len": val_max_len,
                "monitor": monitor,
                "early_stopping": early,
                "early_stopping_patience": patience,
                "scheduler_patience": scheduler_patience,
                "precision": precision,
                "num_workers": num_workers,
                "device": device,
                "limit_train_batches": args.limit_train_batches,
                "limit_val_batches": args.limit_val_batches,
                "subset_train": args.subset_train,
                "subset_val": args.subset_val,
                "max_time_s": args.max_time_s,
                "normalizer": NORMALIZER_VERSION,
            },
            "data": {
                "fingerprint": fp["sha256"],
                "train_manifest_sha256": sha256_file(train_path),
                "val_manifest_sha256": sha256_file(val_path),
                "train_count": len(train_samples),
                "val_count": len(val_samples),
                "train_oversize_gt_320000": oversize_rows(train_samples),
                "val_oversize_gt_320000": oversize_rows(val_samples),
                "oov_train": oov_train,
                "oov_val": oov_val,
                "batch_plan": {
                    "batches": len(plan.batches),
                    "mean_batch_size": round(sum(batch_sizes) / len(batch_sizes), 3),
                    "max_batch_size": max(batch_sizes),
                    "size_histogram": size_histogram,
                    "max_padded_pixels": max(plan.padded_pixels),
                    "oversized_batches": oversized,
                },
            },
            "model_parameters": parameters,
            "device": device,
            "cuda_visible_devices": os.getenv("CUDA_VISIBLE_DEVICES"),
            "gpu_name": torch.cuda.get_device_name(0) if cuda else None,
            "compute_capability": list(torch.cuda.get_device_capability(0))
            if cuda
            else None,
            "torch_cuda_runtime": torch.version.cuda,
            "versions": versions,
            "python": sys.version,
            "selection": selection,
            "resume_signature": {
                "dataset_sha256": fp["sha256"],
                "model": model_cfg,
                "batch_size": batch_size,
                "grad_accum": grad_accum,
                "max_padded_pixels": max_padded,
                "seed": seed,
                "monitor": monitor,
                "train_ids_sha256": sha256(
                    json.dumps([row.sample_id for row in train_samples]).encode()
                ).hexdigest(),
                "val_ids_sha256": sha256(
                    json.dumps([row.sample_id for row in val_samples]).encode()
                ).hexdigest(),
            },
        }
        write_json(out / "run_meta.json", run_meta)
    else:
        run_meta = previous

    print(
        json.dumps(
            {
                "run": str(out),
                "parameters": parameters,
                "train_samples": len(train_samples),
                "val_samples": len(val_samples),
                "batches_per_epoch": len(plan.batches),
                "mean_batch_size": run_meta["data"]["batch_plan"]["mean_batch_size"],
                "effective_batch": run_meta["training"]["effective_batch"],
                "monitor": monitor,
                "resume": str(ckpt) if ckpt else None,
            },
            indent=2,
        ),
        flush=True,
    )

    def stop_on_signal(signum, frame):
        raise KeyboardInterrupt(f"signal {signum}")

    previous_handler = signal.signal(signal.SIGTERM, stop_on_signal)
    started = time.perf_counter()
    interrupted = None
    try:
        trainer.fit(
            module,
            train_dataloaders=train_loader,
            val_dataloaders=val_loader,
            ckpt_path=ckpt,
        )
    except KeyboardInterrupt as exc:
        interrupted = str(exc) or "KeyboardInterrupt"
        print(f"[train] interrupted: {interrupted}", file=sys.stderr, flush=True)
    finally:
        signal.signal(signal.SIGTERM, previous_handler)

    final_checkpoint = out / "checkpoints/final.ckpt"
    trainer.save_checkpoint(final_checkpoint, weights_only=False)
    wall = time.perf_counter() - started
    monitor_cb = next(cb for cb in callbacks if isinstance(cb, ModelCheckpoint))
    early_cb = next((cb for cb in callbacks if isinstance(cb, EarlyStopping)), None)
    epoch_history = {int(record["epoch"]): record for record in prior_epochs}
    for record in run_state.epochs:
        epoch_history[int(record["epoch"])] = record
    merged_epochs = [epoch_history[key] for key in sorted(epoch_history)]
    seen_steps = {int(record["step"]) for record in prior_steps}
    merged_steps = prior_steps + [
        record
        for record in run_state.step_records
        if int(record["step"]) not in seen_steps
    ]
    if interrupted:
        status = "INTERRUPTED"
    elif early_cb is not None and early_cb.stopped_epoch:
        status = "EARLY_STOPPED"
    elif args.max_steps > 0 and int(trainer.global_step) >= args.max_steps:
        status = "MAX_STEPS"
    elif int(trainer.current_epoch) < max_epochs:
        status = "TIME_LIMIT"
    else:
        status = "COMPLETE"
    summary = {
        "status": status,
        "interrupted": interrupted,
        "epochs_completed": int(trainer.current_epoch),
        "global_step": int(trainer.global_step),
        "wall_time_s": round(wall, 3),
        "best_checkpoint": str(monitor_cb.best_model_path),
        "best_score": json_scalar(float(monitor_cb.best_model_score))
        if monitor_cb.best_model_score is not None
        else None,
        "last_checkpoint": str(monitor_cb.last_model_path),
        "final_checkpoint": str(final_checkpoint),
        "early_stopped": bool(early_cb and early_cb.stopped_epoch),
        "epoch_metrics": [
            {key: json_scalar(value) for key, value in record.items()}
            for record in merged_epochs
        ],
        "steps": len(merged_steps),
        "step_time_s_mean": round(
            sum(run_state.step_times) / len(run_state.step_times), 4
        )
        if run_state.step_times
        else None,
        "step_time_s_p50": round(
            sorted(run_state.step_times)[len(run_state.step_times) // 2], 4
        )
        if run_state.step_times
        else None,
        "validation_time_s": [round(value, 3) for value in run_state.validation_times],
        "peak_allocated_mib": round(torch.cuda.max_memory_allocated() / 2**20, 2)
        if cuda
        else None,
        "peak_reserved_mib": round(torch.cuda.max_memory_reserved() / 2**20, 2)
        if cuda
        else None,
        "metrics_csv": str(Path(str(logger.log_dir)) / "metrics.csv"),
        "metrics_csv_all": [
            str(path)
            for path in sorted((out / "logs/csv").glob("version_*/metrics.csv"))
        ],
        "steps_trace": str(out / "steps.jsonl"),
        "finished_at": utc_now(),
    }
    write_jsonl(
        out / "steps.jsonl",
        (
            {key: json_scalar(value) for key, value in record.items()}
            for record in merged_steps
        ),
    )
    write_json(out / "summary.json", summary)
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if not interrupted else 130


if __name__ == "__main__":
    sys.exit(main())
