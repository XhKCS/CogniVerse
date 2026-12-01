"""Manifest-backed BTTR dataset, collate function and area-aware batch sampler.

Images are canonical white-background PNGs (black ink).  BTTR consumes the
inverse: a single-channel float image with bright strokes on a black background,
zero padding and a bool mask where ``True`` marks padding.  The canonical PNG is
an exact pixel inverse of the upstream BMP (verified in Phase 2 evidence), so
``ImageOps.invert`` restores the upstream input exactly.
"""

from __future__ import annotations

import random
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import torch
from PIL import Image, ImageOps
from torch.utils.data import Dataset, Sampler
from torchvision.transforms import ToTensor

from cogniverse.common.files import safe_path, sha256_file
from cogniverse.common.schemas import Sample
from cogniverse.training.bttr_batching import (
    DEFAULT_MAX_BATCH_SIZE,
    DEFAULT_MAX_PADDED_PIXELS,
    BatchPlan,
    epoch_order,
    plan_batches,
)


def open_canonical(root: Path, row: Sample, *, verify_hash: bool = True) -> Image.Image:
    """Open a canonical PNG and optionally verify its frozen byte hash."""
    path = safe_path(root, row.image_path)
    if verify_hash and sha256_file(path) != row.sha256:
        raise ValueError(f"Image SHA256 differs for {row.sample_id}")
    with Image.open(path) as opened:
        if opened.format != "PNG" or opened.size != (row.width, row.height):
            raise ValueError(f"Invalid canonical PNG for {row.sample_id}")
        return opened.copy()


def to_bttr_tensor(image: Image.Image) -> torch.Tensor:
    """Canonical white-on-black -> BTTR bright-on-dark float tensor ``[1,H,W]``."""
    return ToTensor()(ImageOps.invert(image.convert("L")))


class BTTRDataset(Dataset):
    """One manifest sample -> image tensor, word indices and run metadata."""

    def __init__(
        self,
        root: Path,
        samples: Sequence[Sample],
        vocab: Any,
        *,
        verify_hash: bool = False,
    ) -> None:
        self.root = root
        self.samples = list(samples)
        self.vocab = vocab
        self.verify_hash = verify_hash

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, index: int) -> dict[str, Any]:
        row = self.samples[index]
        image = open_canonical(self.root, row, verify_hash=self.verify_hash)
        tokens = self.vocab.words2indices(row.latex_raw.split())
        return {
            "sample_id": row.sample_id,
            "image": to_bttr_tensor(image),
            "tokens": tuple(int(token) for token in tokens),
        }


def collate_bttr(batch: Sequence[dict[str, Any]]) -> Any:
    """Build the upstream ``Batch`` with zero padding and ``True`` padding mask."""
    from bttr.datamodule.datamodule import Batch

    if not batch:
        raise ValueError("Cannot collate an empty batch")
    heights = [int(item["image"].size(1)) for item in batch]
    widths = [int(item["image"].size(2)) for item in batch]
    if any(size < 1 for size in heights + widths):
        raise ValueError("Empty image in batch")
    max_height, max_width = max(heights), max(widths)
    images = torch.zeros(len(batch), 1, max_height, max_width)
    mask = torch.ones(len(batch), max_height, max_width, dtype=torch.bool)
    for index, item in enumerate(batch):
        image = item["image"]
        if image.dim() != 3 or image.size(0) != 1:
            raise ValueError("BTTR images must be [1, H, W]")
        height, width = image.size(1), image.size(2)
        images[index, :, :height, :width] = image
        mask[index, :height, :width] = False
    return Batch(
        img_bases=[item["sample_id"] for item in batch],
        imgs=images,
        mask=mask,
        indices=[list(item["tokens"]) for item in batch],
    )


class BTTRBatchSampler(Sampler[list[int]]):
    """Fixed area-aware batch membership with deterministic per-epoch batch order.

    This mirrors upstream ``data_iterator`` plus ``DataLoader(shuffle=True)``:
    samples are packed once by raster area for the whole run and only the order
    of the resulting batches changes between epochs.  Batch count therefore stays
    constant, which keeps Lightning's epoch bookkeeping simple.
    """

    def __init__(
        self,
        dims: Sequence[tuple[int, int]],
        *,
        seed: int,
        max_batch_size: int = DEFAULT_MAX_BATCH_SIZE,
        max_padded_pixels: int = DEFAULT_MAX_PADDED_PIXELS,
        shuffle: bool = True,
    ) -> None:
        self.dims = [(int(height), int(width)) for height, width in dims]
        self.seed = seed
        self.max_batch_size = max_batch_size
        self.max_padded_pixels = max_padded_pixels
        self.shuffle = shuffle
        self.epoch = 0
        # Lightning calls ``set_epoch`` through ``batch_sampler.sampler``.
        self.sampler = self
        self.plan: BatchPlan = plan_batches(
            self.dims,
            max_batch_size=max_batch_size,
            max_padded_pixels=max_padded_pixels,
            order=epoch_order(self.dims, seed=seed, epoch=0),
        )

    def set_epoch(self, epoch: int) -> None:
        self.epoch = int(epoch)

    def __iter__(self) -> Iterator[list[int]]:
        batches = list(self.plan.batches)
        if self.shuffle:
            random.Random(f"bttr-batch-order:{self.seed}:{self.epoch}").shuffle(batches)
        yield from batches

    def __len__(self) -> int:
        return len(self.plan.batches)


def verify_manifest_images(root: Path, samples: Sequence[Sample]) -> int:
    """Verify every image hash and size once before training."""
    for row in samples:
        open_canonical(root, row, verify_hash=True).close()
    return len(samples)


def target_tokens(samples: Sequence[Sample]) -> dict[str, tuple[str, ...]]:
    """Gold latex-v1 token sequences keyed by sample ID for validation Norm-EM."""
    from cogniverse.common.latex import analyze_latex

    targets = {}
    for row in samples:
        analysis = analyze_latex(row.latex_target)
        if analysis.error:
            raise ValueError(
                f"Invalid gold target for {row.sample_id}: {analysis.error}"
            )
        targets[row.sample_id] = analysis.tokens
    return targets


def dataset_dims(samples: Sequence[Sample]) -> list[tuple[int, int]]:
    return [(row.height, row.width) for row in samples]


def oversize_rows(
    samples: Sequence[Sample], *, threshold: int = 320_000
) -> list[dict[str, int | str]]:
    """List images above the upstream MAX_SIZE, which upstream would drop."""
    return [
        {
            "sample_id": row.sample_id,
            "width": row.width,
            "height": row.height,
            "pixels": row.width * row.height,
        }
        for row in samples
        if row.width * row.height > threshold
    ]
