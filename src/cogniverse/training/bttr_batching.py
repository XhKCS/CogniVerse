"""Deterministic, area-aware batching shared by the BTTR training data layer.

The upstream ``data_iterator`` silently drops expressions longer than 200 tokens
and images above 320,000 pixels.  The frozen manifests contain one train image
(330,240 px) and one val image (367,647 px) above that threshold, so this module
plans batches explicitly instead: every sample is assigned to exactly one batch,
and an oversized image becomes a singleton batch rather than being skipped.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass

DEFAULT_MAX_PADDED_PIXELS = 1_500_000
DEFAULT_MAX_BATCH_SIZE = 8


@dataclass(frozen=True)
class BatchPlan:
    """A deterministic epoch plan.

    ``padded_pixels`` is ``len(batch) * max_height * max_width`` for each batch,
    i.e. the area of the zero-padded tensor handed to the encoder.
    """

    batches: list[list[int]]
    padded_pixels: list[int]
    oversized: list[int]

    @property
    def sample_count(self) -> int:
        return sum(len(batch) for batch in self.batches)

    def coverage(self, size: int) -> bool:
        seen = sorted(index for batch in self.batches for index in batch)
        return seen == list(range(size))


def epoch_order(
    dims: Sequence[tuple[int, int]], *, seed: int, epoch: int, shuffle: bool = True
) -> list[int]:
    """Shuffle then sort by raster area, mirroring upstream's area ordering."""
    order = list(range(len(dims)))
    rng = random.Random(f"bttr-batches:{seed}:{epoch}")
    if shuffle:
        rng.shuffle(order)
    # Stable sort keeps the shuffled order for equal areas.
    order.sort(key=lambda index: dims[index][0] * dims[index][1])
    return order


def plan_batches(
    dims: Sequence[tuple[int, int]],
    *,
    max_batch_size: int = DEFAULT_MAX_BATCH_SIZE,
    max_padded_pixels: int = DEFAULT_MAX_PADDED_PIXELS,
    order: Sequence[int] | None = None,
) -> BatchPlan:
    """Pack indexes into area-bounded batches without losing any sample.

    A batch is closed when adding the next sample would exceed either the sample
    count or ``max_padded_pixels`` (computed on the padded rectangle).  A sample
    whose own rectangle is larger than the budget is still emitted as a
    singleton; it is listed in ``oversized`` so the caller can report it.
    """
    if max_batch_size < 1 or max_padded_pixels < 1:
        raise ValueError("Batch limits must be positive")
    if not dims:
        return BatchPlan([], [], [])
    hints = list(range(len(dims))) if order is None else list(order)
    if sorted(hints) != list(range(len(dims))):
        raise ValueError("Order must be a permutation of all sample indexes")

    batches: list[list[int]] = []
    padded: list[int] = []
    current: list[int] = []
    max_height = max_width = 0

    def close() -> None:
        nonlocal current, max_height, max_width
        if current:
            batches.append(current)
            padded.append(len(current) * max_height * max_width)
            current = []
            max_height = max_width = 0

    for index in hints:
        height, width = dims[index]
        if height < 1 or width < 1:
            raise ValueError("Image dimensions must be positive")
        next_height = max(max_height, height)
        next_width = max(max_width, width)
        if current and (
            len(current) >= max_batch_size
            or (len(current) + 1) * next_height * next_width > max_padded_pixels
        ):
            close()
            next_height, next_width = height, width
        current.append(index)
        max_height, max_width = next_height, next_width
    close()

    plan = BatchPlan(
        batches=batches,
        padded_pixels=padded,
        oversized=[
            index
            for index, (height, width) in enumerate(dims)
            if height * width > max_padded_pixels
        ],
    )
    if not plan.coverage(len(dims)):
        raise ValueError("Batch plan does not cover every sample exactly once")
    return plan


def shuffled_plan(
    dims: Sequence[tuple[int, int]],
    *,
    seed: int,
    epoch: int,
    max_batch_size: int = DEFAULT_MAX_BATCH_SIZE,
    max_padded_pixels: int = DEFAULT_MAX_PADDED_PIXELS,
    shuffle_batches: bool = True,
) -> BatchPlan:
    """Build an epoch plan with deterministic sample and batch-level shuffling."""
    order = epoch_order(dims, seed=seed, epoch=epoch)
    plan = plan_batches(
        dims,
        max_batch_size=max_batch_size,
        max_padded_pixels=max_padded_pixels,
        order=order,
    )
    if shuffle_batches:
        random.Random(f"bttr-batch-order:{seed}:{epoch}").shuffle(plan.batches)
    return plan


def stratified_subset(
    token_counts: Sequence[int],
    count: int,
    *,
    seed: int,
    extra: Sequence[int] = (),
) -> list[int]:
    """Select a deterministic length-stratified subset, plus explicit extras.

    The population is split into three equal-size length strata and each receives
    an equal share of ``count``.  Remaining slots go to the middle then short
    strata, which keeps the overfit probe representative without special-casing
    any particular formula.
    """
    total = len(token_counts)
    if count < 1 or count > total:
        raise ValueError("Subset size must be within the population")
    if count == total:
        selected = list(range(total))
    else:
        order = sorted(range(total), key=lambda index: (token_counts[index], index))
        strata = [order[(k * total) // 3 : ((k + 1) * total) // 3] for k in range(3)]
        share, remainder = divmod(count, 3)
        quotas = [share, share, share]
        for _ in range(remainder):
            quotas[[1, 0, 2][_ % 3]] += 1
        rng = random.Random(f"bttr-subset:{seed}")
        selected = []
        for stratum, quota in zip(strata, quotas):
            selected.extend(rng.sample(stratum, min(quota, len(stratum))))
        remaining = [index for index in range(total) if index not in set(selected)]
        shortfall = count - len(set(selected))
        if shortfall > 0:
            selected.extend(rng.sample(remaining, shortfall))
        selected = sorted(set(selected))
    selected.extend(index for index in extra if index not in selected)
    return sorted(selected)
