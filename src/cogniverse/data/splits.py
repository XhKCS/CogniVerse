"""Group-aware deterministic splitting and cross-split duplicate audits."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import replace
from itertools import combinations
from random import Random
from statistics import median

from cogniverse.common.schemas import OFFICIAL_TESTS, Sample

PHASH_RADIUS = 4


def length_bin(count: float) -> int:
    return min(int(count // 5), 12)


def exact_matches(
    samples: Iterable[Sample], field: str
) -> Iterable[tuple[Sample, Sample]]:
    grouped = defaultdict(list)
    for row in samples:
        grouped[getattr(row, field)].append(row)
    for group in grouped.values():
        yield from combinations(group, 2)


def resolve_exact(samples: list[Sample]) -> tuple[list[Sample], list[dict]]:
    """Keep official test rows and connect exact duplicate train groups before splitting."""
    excluded, conflicts = set(), []
    groups = {row.group_id: row.group_id for row in samples if row.split == "train"}

    def representative(group: str) -> str:
        while groups[group] != group:
            group = groups[group]
        return group

    for field in ("source_id", "pixel_sha256", "sha256"):
        for left, right in exact_matches(samples, field):
            if left.split == right.split == "train":
                a, b = sorted(
                    [representative(left.group_id), representative(right.group_id)]
                )
                groups[b] = a
            if left.split == right.split:
                continue
            train = next((row for row in (left, right) if row.split == "train"), None)
            conflicts.append(
                {
                    "kind": field,
                    "sample_ids": [left.sample_id, right.sample_id],
                    "splits": [left.split, right.split],
                    "decision": "exclude_train" if train else "retain_official_tests",
                }
            )
            if train:
                excluded.add(train.sample_id)
    kept = [
        replace(row, group_id=representative(row.group_id))
        if row.split == "train"
        else row
        for row in samples
        if row.sample_id not in excluded
    ]
    return kept, conflicts


def split_train(samples: list[Sample], seed: int) -> tuple[list[Sample], list[Sample]]:
    groups = defaultdict(list)
    for row in sorted(samples, key=lambda row: row.sample_id):
        groups[row.group_id or row.sample_id].append(row)
    bins = defaultdict(list)
    for rows in groups.values():
        bins[length_bin(median(row.token_count for row in rows))].append(rows)
    rng = Random(seed)
    selected = set()
    for key in sorted(bins):
        bucket = bins[key]
        rng.shuffle(bucket)
        bucket.sort(key=len, reverse=True)
        remaining = round(sum(map(len, bucket)) / 10)
        for group in bucket:
            if len(group) <= remaining:
                selected.update(row.sample_id for row in group)
                remaining -= len(group)
    desired = round(len(samples) / 10)
    # Correct bin rounding with singleton groups; preserve whole writer groups.
    singletons = [rows[0].sample_id for rows in groups.values() if len(rows) == 1]
    rng.shuffle(singletons)
    difference = desired - len(selected)
    if difference > 0:
        selected.update([sid for sid in singletons if sid not in selected][:difference])
    elif difference < 0:
        selected.difference_update(
            [sid for sid in singletons if sid in selected][:-difference]
        )
    train, val = [], []
    for row in samples:
        (val if row.sample_id in selected else train).append(
            replace(row, split="val") if row.sample_id in selected else row
        )
    if (
        not train
        or not val
        or {row.group_id for row in train} & {row.group_id for row in val}
    ):
        raise ValueError(
            "Source does not support a non-empty disjoint group-aware split"
        )
    return train, val


def train_subset(rows: list[Sample], seed: int) -> list[Sample]:
    bins = defaultdict(list)
    for row in sorted(rows, key=lambda sample: sample.sample_id):
        bins[length_bin(row.token_count)].append(row)
    remainder = round(len(rows) / 4) - sum(len(group) // 4 for group in bins.values())
    larger = set(sorted(bins, key=lambda key: (-(len(bins[key]) % 4), key))[:remainder])
    rng = Random(seed)
    selected = [
        row
        for key in sorted(bins)
        for row in rng.sample(bins[key], len(bins[key]) // 4 + (key in larger))
    ]
    return sorted(selected, key=lambda row: row.sample_id)


def near_matches(samples: Iterable[Sample], radius: int = PHASH_RADIUS) -> list[dict]:
    """Find every pair within radius by indexing radius + 1 disjoint bit bands."""
    bands = radius + 1
    boundaries = [(64 * n // bands, 64 * (n + 1) // bands) for n in range(bands)]
    buckets = defaultdict(list)
    candidates = []
    for row in sorted(samples, key=lambda sample: sample.sample_id):
        signature = int(row.phash, 16)
        keys = [(a, (signature >> a) & ((1 << (b - a)) - 1)) for a, b in boundaries]
        visited = set()
        for key in keys:
            for other, other_signature in buckets[key]:
                if other.split == row.split or other.sample_id in visited:
                    continue
                visited.add(other.sample_id)
                distance = (signature ^ other_signature).bit_count()
                if distance <= radius:
                    review_id = f"{other.sample_id}--{row.sample_id}"
                    candidates.append(
                        {
                            "review_id": review_id,
                            "sample_ids": [other.sample_id, row.sample_id],
                            "splits": [other.split, row.split],
                            "image_paths": [other.image_path, row.image_path],
                            "same_target": other.latex_target == row.latex_target,
                            "different_official_tests": other.split in OFFICIAL_TESTS
                            and row.split in OFFICIAL_TESTS,
                            "distance": distance,
                            "decision": "pending_review",
                        }
                    )
            buckets[key].append((row, signature))
    return sorted(candidates, key=lambda row: (row["distance"], row["review_id"]))
