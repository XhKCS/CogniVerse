#!/usr/bin/env python3
"""Build and audit the P6 SFT data for the E4 25% LoRA experiment.

E4 uses only the repository's frozen 25% train subset (1,988 formulas) and the
884-row internal validation split.  The existing ``data/sft`` export was built
with the historical P4 prompt, so it cannot be used for the current P6
Qwen3-VL configuration.  This script writes an E4-specific export under
``data/sft_e4`` and leaves ``data/sft`` untouched.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

import yaml

from cogniverse.common.files import sha256_file, write_json
from cogniverse.data.manifest import read_manifest
from cogniverse.common.schemas import Sample

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "sft_e4"
MANIFESTS = ROOT / "data" / "manifests"


def prompt_from_config(path: Path) -> str:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    prompt = data.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError(f"No prompt in {path}")
    return prompt.strip()


def render_row(sample: Sample, prompt: str) -> dict:
    return {
        "conversations": [
            {"from": "human", "value": "<image>" + prompt},
            {"from": "gpt", "value": sample.latex_target},
        ],
        "images": [sample.image_path],
    }


def registry() -> dict:
    common = {
        "columns": {"messages": "conversations", "images": "images"},
        "file_name": "",
        "formatting": "sharegpt",
        "tags": {
            "role_tag": "from",
            "content_tag": "value",
            "user_tag": "human",
            "assistant_tag": "gpt",
        },
    }
    out = {}
    for name in ("crohme_train25", "crohme_val"):
        item = dict(common)
        item["file_name"] = f"{name}.json"
        out[name] = item
    return out


def audit(
    train25: list[Sample],
    val: list[Sample],
    train: list[Sample],
    *,
    prompt: str,
    prompt_path: Path,
    sft_paths: dict[str, Path],
) -> dict:
    train_by_id = {row.sample_id: row for row in train}
    if len(train_by_id) != len(train):
        raise ValueError("Duplicate train IDs")
    if len({row.sample_id for row in train25}) != len(train25):
        raise ValueError("Duplicate train25 IDs")

    missing = sorted({row.sample_id for row in train25} - train_by_id.keys())
    if missing:
        raise ValueError(f"train25 has IDs absent from train: {missing[:5]}")
    divergent = [
        row.sample_id
        for row in train25
        if asdict(train_by_id[row.sample_id]) != asdict(row)
    ]
    if divergent:
        raise ValueError(f"train25 rows differ from train: {divergent[:5]}")

    train25_groups = {row.group_id for row in train25 if row.group_id}
    val_groups = {row.group_id for row in val if row.group_id}
    if train25_groups & val_groups:
        raise ValueError("train25 and val share a group_id")

    test_sets = {}
    for split in ("test2014", "test2016", "test2019"):
        rows = read_manifest(MANIFESTS / f"{split}.jsonl", split)
        test_sets[split] = {row.sample_id for row in rows}
    used_ids = {row.sample_id for row in train25} | {row.sample_id for row in val}
    leaked = sorted(used_ids & set().union(*test_sets.values()))
    if leaked:
        raise ValueError(f"E4 data overlaps official test IDs: {leaked[:5]}")

    image_errors = []
    for row in train25 + val:
        path = ROOT / "data" / row.image_path
        if not path.is_file():
            image_errors.append((row.sample_id, "missing"))
        elif sha256_file(path) != row.sha256:
            image_errors.append((row.sample_id, "sha256"))
    if image_errors:
        raise ValueError(f"Image audit failed: {image_errors[:5]}")

    if "<image>" in prompt:
        raise ValueError("P6 prompt must not contain the SFT image placeholder")

    p6 = prompt_from_config(ROOT / "configs" / "vlm_lora.yaml")
    p6_zero = prompt_from_config(ROOT / "configs" / "vlm_zero.yaml")
    if prompt != p6 or p6 != p6_zero:
        raise ValueError("E4 prompt is not the shared P6 prompt")

    def hist(rows):
        return {
            "count": len(rows),
            "length_bins_5": dict(
                Counter((row.token_count // 5) * 5 for row in rows)
            ),
            "tags": dict(Counter(tag for row in rows for tag in row.tags)),
        }

    payload = {
        "schema": "e4-sft-audit-v1",
        "purpose": "E4 25% LoRA exploratory arm",
        "prompt_version": "P6",
        "prompt": prompt,
        "prompt_sha256": sha256(prompt.encode()).hexdigest(),
        "prompt_config": str(prompt_path.relative_to(ROOT)),
        "source_manifests": {
            "train": "data/manifests/train.jsonl",
            "train25": "data/manifests/train25.jsonl",
            "val": "data/manifests/val.jsonl",
        },
        "source_manifest_sha256": {
            "train": sha256_file(MANIFESTS / "train.jsonl"),
            "train25": sha256_file(MANIFESTS / "train25.jsonl"),
            "val": sha256_file(MANIFESTS / "val.jsonl"),
        },
        "sft_sha256": {
            name: sha256_file(path) for name, path in sft_paths.items()
        },
        "counts": {"train": len(train), "train25": len(train25), "val": len(val)},
        "train25_subset_of_train": True,
        "train25_val_group_disjoint": True,
        "official_test_overlap": False,
        "image_sha256_checked": len(train25) + len(val),
        "train25_histogram": hist(train25),
        "train_histogram": hist(train),
        "val_histogram": hist(val),
        "checks": {
            "train25_ids_subset_train": True,
            "train25_rows_equal_train": True,
            "train25_val_group_disjoint": True,
            "no_official_test_id_overlap": True,
            "image_sha256_all_match": True,
            "p6_prompt_shared": True,
        },
    }
    payload["sha256"] = sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="replace data/sft_e4")
    args = parser.parse_args()

    if OUT.exists() and any(OUT.iterdir()) and not args.force:
        raise SystemExit(f"{OUT} already exists; pass --force to rebuild")
    if OUT.exists() and args.force:
        import shutil

        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    prompt_path = ROOT / "configs" / "vlm_lora.yaml"
    prompt = prompt_from_config(prompt_path)
    train = read_manifest(MANIFESTS / "train.jsonl", "train")
    train25 = read_manifest(MANIFESTS / "train25.jsonl", "train25")
    val = read_manifest(MANIFESTS / "val.jsonl", "val")

    sft_paths = {}
    for name, rows in (("crohme_train25", train25), ("crohme_val", val)):
        path = OUT / f"{name}.json"
        write_json(path, [render_row(row, prompt) for row in rows])
        sft_paths[name] = path
    write_json(OUT / "dataset_info.json", registry())

    audit_payload = audit(
        train25,
        val,
        train,
        prompt=prompt,
        prompt_path=prompt_path,
        sft_paths=sft_paths,
    )
    write_json(OUT / "audit.json", audit_payload)

    print(
        json.dumps(
            {
                "status": "PASS",
                "output": str(OUT.relative_to(ROOT)),
                "counts": audit_payload["counts"],
                "prompt_sha256": audit_payload["prompt_sha256"],
                "sft_sha256": audit_payload["sft_sha256"],
                "audit_sha256": audit_payload["sha256"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
