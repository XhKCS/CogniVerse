"""Run one upstream BTTR optimizer step and held-out train-image beam decode."""

import argparse
import io
import json
import math
import os
from hashlib import file_digest
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

import pytorch_lightning as pl
import torch
import yaml
from bttr.datamodule.datamodule import collate_fn, data_iterator, vocab
from bttr.lit_bttr import LitBTTR
from PIL import Image
from pytorch_lightning.callbacks import ModelCheckpoint
from torch.utils.data import DataLoader

from cogniverse.phase0.archive import sample_train


class FitOnlyBTTR(LitBTTR):
    def transfer_batch_to_device(self, batch, device, dataloader_idx):
        return batch.to(device)


class StepProbe(pl.Callback):
    def __init__(self) -> None:
        self.loss = None
        self.grad_norm = None

    def on_before_optimizer_step(self, trainer, pl_module, optimizer):
        grad = pl_module.bttr.decoder.proj.weight.grad
        self.grad_norm = float(grad.norm()) if grad is not None else None
        if (
            self.grad_norm is None
            or not math.isfinite(self.grad_norm)
            or self.grad_norm <= 0
        ):
            raise RuntimeError(f"Invalid decoder projection gradient: {self.grad_norm}")

    def on_train_batch_end(self, trainer, pl_module, outputs, batch, batch_idx):
        self.loss = float(outputs["loss"])
        if not math.isfinite(self.loss):
            raise RuntimeError(f"Non-finite BTTR loss: {self.loss}")


def load_samples(path: Path, seed: int) -> list:
    with ZipFile(path) as archive:
        rows = sample_train(archive, count=3, seed=seed)
        samples = []
        for source_id, latex in rows:
            payload = archive.read(f"train/{source_id}.bmp")
            with Image.open(io.BytesIO(payload)) as image:
                samples.append((source_id, image.copy(), latex.split()))
    return samples


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/bttr.yaml"))
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--device", choices=("cpu", "cuda"), required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.device == "cuda" and torch.cuda.device_count() != 1:
        parser.error("Expose exactly one GPU via CUDA_VISIBLE_DEVICES for CUDA smoke.")

    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    archive = args.archive or Path(config["data"]["zipfile_path"])
    with archive.open("rb") as file:
        data_sha = file_digest(file, "sha256").hexdigest()
    pl.seed_everything(config["seed"])
    torch.set_num_threads(2)
    samples = load_samples(archive, config["seed"])
    train = data_iterator(samples[:2], batch_size=2)
    val = data_iterator(samples[2:], batch_size=1)
    train_batch = collate_fn(train)
    args.work_dir.mkdir(parents=True, exist_ok=False)
    probe = StepProbe()
    checkpoint = ModelCheckpoint(
        dirpath=args.work_dir, monitor="val_ExpRate", mode="max", save_top_k=1
    )
    smoke_config = config["model"] | {"beam_size": 3, "max_len": 16}
    model = FitOnlyBTTR(**smoke_config)
    trainer = pl.Trainer(
        accelerator="gpu" if args.device == "cuda" else "cpu",
        devices=1,
        max_epochs=1,
        limit_train_batches=1,
        limit_val_batches=1,
        num_sanity_val_steps=0,
        logger=False,
        enable_progress_bar=False,
        enable_model_summary=False,
        callbacks=[probe, checkpoint],
        default_root_dir=args.work_dir,
    )
    if args.device == "cuda":
        torch.cuda.reset_peak_memory_stats()
    start = perf_counter()
    trainer.fit(
        model,
        train_dataloaders=DataLoader(train, collate_fn=collate_fn),
        val_dataloaders=DataLoader(val, collate_fn=collate_fn),
    )
    saved_model = FitOnlyBTTR.load_from_checkpoint(
        checkpoint.best_model_path, map_location="cpu"
    )
    device = torch.device(args.device)
    saved_model.to(device).eval()
    val_batch = collate_fn(val).to(device)
    with torch.inference_mode():
        hypotheses = saved_model.bttr.beam_search(
            val_batch.imgs,
            val_batch.mask,
            smoke_config["beam_size"],
            smoke_config["max_len"],
        )
        prediction = max(
            hypotheses, key=lambda hyp: hyp.score / len(hyp) ** smoke_config["alpha"]
        )
        raw_output = vocab.indices2label(prediction.seq)
        if not math.isfinite(float(prediction.score)):
            raise RuntimeError("BTTR beam score is non-finite")
    if trainer.global_step != 1 or probe.loss is None or probe.grad_norm is None:
        raise RuntimeError(
            "BTTR smoke did not complete exactly one verified optimizer step"
        )
    report = {
        "status": "PASS",
        "experiment": "phase0_non_formal",
        "device": args.device,
        "cuda_visible_devices": os.getenv("CUDA_VISIBLE_DEVICES")
        if args.device == "cuda"
        else None,
        "torch": torch.__version__,
        "lightning": pl.__version__,
        "archive_sha256": data_sha,
        "archive_split": "train",
        "seed": config["seed"],
        "local_train_ids": list(train_batch.img_bases),
        "local_held_out_ids": list(val_batch.img_bases),
        "train_tensor_shape": list(train_batch.imgs.shape),
        "train_mask_padding_pixels": int(train_batch.mask.sum()),
        "parameters": sum(p.numel() for p in saved_model.parameters()),
        "global_step": trainer.global_step,
        "training_loss": probe.loss,
        "decoder_projection_grad_norm": probe.grad_norm,
        "val_loss": float(trainer.callback_metrics["val_loss"]),
        "hypothesis_count": len(hypotheses),
        "raw_output": raw_output,
        "reloaded_checkpoint": Path(checkpoint.best_model_path).name,
        "elapsed_s": round(perf_counter() - start, 3),
        "peak_cuda_allocated_mib": round(torch.cuda.max_memory_allocated() / 2**20, 2)
        if args.device == "cuda"
        else None,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
