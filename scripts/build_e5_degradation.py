#!/usr/bin/env python3
"""Build the frozen E5 robustness dataset from official CROHME test2019.

Selection is structural, deterministic and label-only; no model output is used.
For each selected source image the script writes seven independent dataset
roots (clean + six frozen degradations), each with its own manifest and
fingerprint so the existing evaluation runner can consume it unchanged.

Usage:
  PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/build_e5_degradation.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

from cogniverse.common.files import (
    read_jsonl,
    sha256_file,
    write_json,
    write_jsonl,
)
from cogniverse.data.degrade import CONDITION_ORDER, CONDITIONS, degrade
from cogniverse.data.manifest import frozen_manifest
from cogniverse.data.prepare import phash

ROOT = Path(__file__).resolve().parents[1]
PRIMARY_ORDER = (
    "integral_sum",
    "root",
    "fraction",
    "superscript",
    "subscript",
    "plain",
)
LENGTH_BINS = ("<10", "10-14", "15-19", "20-29", "30+")
CONTRACT = "e5-synthetic-degradation-v1"


def primary(tags: list[str]) -> str:
    for tag in PRIMARY_ORDER:
        if tag in tags:
            return tag
    return "plain"


def length_bin(tokens: int) -> str:
    if tokens < 10:
        return "<10"
    if tokens < 15:
        return "10-14"
    if tokens < 20:
        return "15-19"
    if tokens < 30:
        return "20-29"
    return "30+"


def allocate(total: int, counts: dict[str, int]) -> dict[str, int]:
    """Largest-remainder allocation over non-empty buckets."""
    keys = [key for key, value in counts.items() if value > 0]
    denominator = sum(counts.values())
    if denominator == 0:
        return {}
    exact = {key: total * counts[key] / denominator for key in keys}
    result = {key: int(exact[key]) for key in keys}
    remainders = sorted(keys, key=lambda key: (-(exact[key] - result[key]), key))
    for key in remainders[: total - sum(result.values())]:
        result[key] += 1
    return result


def select(rows: list[dict], total: int, seed: int) -> tuple[list[dict], dict]:
    """Proportional primary-structure quotas, length-stratified within each."""
    if total < 1 or total > len(rows):
        raise ValueError("E5 selection size is out of range")
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[primary(row["tags"])].append(row)
    quotas = allocate(total, {key: len(value) for key, value in groups.items()})

    selected: list[dict] = []
    seen_targets: set[str] = set()
    skipped: list[dict] = []
    stratum_rows: dict[str, int] = {}
    for stratum in PRIMARY_ORDER:
        candidates = groups.get(stratum, [])
        quota = quotas.get(stratum, 0)
        if not quota:
            continue
        bins: dict[str, list[dict]] = defaultdict(list)
        for row in candidates:
            bins[length_bin(row["token_count"])].append(row)
        bin_quotas = allocate(quota, {key: len(value) for key, value in bins.items()})
        picked: list[dict] = []
        for bin_name in LENGTH_BINS:
            bucket = bins.get(bin_name, [])
            if not bucket:
                continue
            # Deterministic, independent order per stratum and length bin.
            key = f"{seed}:{stratum}:{bin_name}".encode()
            offset = int.from_bytes(hashlib.sha256(key).digest()[:8], "big")
            bucket = sorted(
                bucket,
                key=lambda row: hashlib.sha256(
                    f"{offset}:{row['sample_id']}".encode()
                ).hexdigest(),
            )
            for row in bucket:
                if len(picked) >= bin_quotas.get(bin_name, 0):
                    break
                if row["latex_target"] in seen_targets:
                    skipped.append(
                        {"sample_id": row["sample_id"], "reason": "duplicate_target"}
                    )
                    continue
                picked.append(row)
                seen_targets.add(row["latex_target"])
        # Backfill from the same stratum if duplicate removal left a gap.
        if len(picked) < quota:
            chosen = {row["sample_id"] for row in picked}
            for row in candidates:
                if len(picked) >= quota:
                    break
                if row["sample_id"] in chosen:
                    continue
                if row["latex_target"] in seen_targets:
                    skipped.append(
                        {"sample_id": row["sample_id"], "reason": "duplicate_target"}
                    )
                    continue
                picked.append(row)
                seen_targets.add(row["latex_target"])
        if len(picked) != quota:
            raise ValueError(f"Could not fill stratum {stratum}: {len(picked)}/{quota}")
        selected.extend(picked)
        stratum_rows[stratum] = len(picked)

    selected.sort(key=lambda row: row["sample_id"])
    if len(selected) != total:
        raise ValueError(f"Selected {len(selected)} rows, expected {total}")
    summary = {
        "strata": stratum_rows,
        "strata_quota": quotas,
        "tags": dict(Counter(tag for row in selected for tag in row["tags"])),
        "lengths": dict(Counter(length_bin(row["token_count"]) for row in selected)),
        "nested": sum("nested" in row["tags"] for row in selected),
        "skipped_duplicate_targets": skipped,
        "selected_ids": [row["sample_id"] for row in selected],
    }
    return selected, summary


def manifest_row(
    row: dict, *, image_path: str, image: Image.Image, png_sha256: str
) -> dict:
    gray = image.convert("L")
    pixel_sha = hashlib.sha256(
        f"L:{gray.width}x{gray.height}\0".encode() + gray.tobytes()
    ).hexdigest()
    updated = dict(row)
    updated.update(
        image_path=image_path,
        width=gray.width,
        height=gray.height,
        sha256=png_sha256,
        pixel_sha256=pixel_sha,
        phash=phash(gray),
    )
    return updated


def write_condition(
    *,
    out: Path,
    condition: str,
    selected: list[dict],
    source_root: Path,
    seed: int,
) -> Path:
    root = out / condition
    images = root / "images"
    images.mkdir(parents=True)
    rows = []
    transforms = []
    for source in selected:
        sample_id = source["sample_id"]
        source_path = source_root / source["image_path"]
        with Image.open(source_path) as opened:
            image = opened.convert("L")
        if condition == "clean":
            target = images / f"{sample_id}.png"
            target.write_bytes(source_path.read_bytes())
            params = {"type": "clean"}
            output_image = image
        else:
            result = degrade(image, condition, sample_id=sample_id, seed=seed)
            target = images / f"{sample_id}.png"
            result.image.save(target, format="PNG")
            params = result.params
            output_image = result.image
        rows.append(
            manifest_row(
                source,
                image_path=f"images/{sample_id}.png",
                image=output_image,
                png_sha256=sha256_file(target),
            )
        )
        transforms.append(
            {
                "sample_id": sample_id,
                "source_id": source["source_id"],
                "condition": condition,
                "image_path": f"images/{sample_id}.png",
                "source_image_path": source["image_path"],
                "source_sha256": source["sha256"],
                "sha256": sha256_file(target),
                "params": params,
            }
        )
    manifest = root / "manifests" / "test2019.jsonl"
    manifest.parent.mkdir()
    write_jsonl(manifest, rows)
    transforms_dir = out / "transforms"
    transforms_dir.mkdir(exist_ok=True)
    write_jsonl(transforms_dir / f"{condition}.jsonl", transforms)
    payload = {
        "contract": CONTRACT,
        "condition": condition,
        "params": CONDITIONS[condition],
        "seed": seed,
        "count": len(rows),
        "source_split": "test2019",
        "source_manifest_sha256": sha256_file(
            ROOT / "data" / "manifests" / "test2019.jsonl"
        ),
        "normalizer": "latex-v1",
        "manifests": {"test2019": sha256_file(manifest)},
    }
    fingerprint = payload | {
        "sha256": hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
    }
    write_json(root / "dataset_fingerprint.json", fingerprint)
    # Exercise the exact reader used by the runner.
    _, _, verified = frozen_manifest(root, "test2019")
    if len(verified) != len(rows):
        raise ValueError(f"{condition}: manifest verification failed")
    return root


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-split", default="test2019")
    parser.add_argument("--n", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "e5")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.source_split != "test2019":
        raise SystemExit("E5 freezes test2019 only")
    out = args.out.resolve()
    if out.exists():
        if not args.force:
            raise SystemExit(f"{out} exists; pass --force to rebuild the E5 dataset")
        if out != (ROOT / "data" / "e5").resolve():
            raise SystemExit("Refusing to remove an unexpected directory")
        shutil.rmtree(out)
    out.mkdir(parents=True)

    source_manifest = ROOT / "data" / "manifests" / f"{args.source_split}.jsonl"
    rows = list(read_jsonl(source_manifest))
    selected, selection = select(rows, args.n, args.seed)
    selection |= {
        "contract": CONTRACT,
        "seed": args.seed,
        "n": args.n,
        "source_split": args.source_split,
        "source_manifest": str(source_manifest.relative_to(ROOT)),
        "source_manifest_sha256": sha256_file(source_manifest),
        "policy": {
            "primary_priority": list(PRIMARY_ORDER),
            "primary_quota": "proportional to test2019",
            "within_primary": "proportional to token-length bins",
            "duplicate_targets": "at most one per normalized latex_target",
        },
    }
    write_json(out / "selection.json", selection)
    write_jsonl(out / "selected.jsonl", selected)

    for condition in CONDITION_ORDER:
        root = write_condition(
            out=out,
            condition=condition,
            selected=selected,
            source_root=ROOT / "data",
            seed=args.seed,
        )
        print(f"[ok] {condition}: {root}")
    print(json.dumps(selection["strata"], ensure_ascii=False, sort_keys=True))
    print(f"E5 dataset ready at {out} ({len(selected)} sources x {len(CONDITION_ORDER)} conditions)")


if __name__ == "__main__":
    main()
