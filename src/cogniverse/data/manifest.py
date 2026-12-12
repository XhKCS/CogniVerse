"""Read and verify canonical manifest records."""

import json
import re
from hashlib import sha256
from pathlib import Path

from PIL import Image

from cogniverse.common.files import read_jsonl, safe_path, sha256_file
from cogniverse.common.latex import analyze_latex, structure
from cogniverse.common.schemas import SPLITS, Sample

HEX256 = re.compile(r"[0-9a-f]{64}\Z")


def read_manifest(path: Path, expected_split: str | None = None) -> list[Sample]:
    expected_split = "train" if expected_split == "train25" else expected_split
    ids = set()
    rows = []
    for record in read_jsonl(path):
        row = Sample(**record)
        if (
            not row.sample_id
            or not row.source_id
            or row.split not in SPLITS
            or (expected_split and row.split != expected_split)
            or row.sample_id in ids
            or row.width < 1
            or row.height < 1
            or not HEX256.fullmatch(row.sha256)
            or not HEX256.fullmatch(row.pixel_sha256)
            or not re.fullmatch("[0-9a-f]{16}", row.phash)
        ):
            raise ValueError(
                f"Invalid, duplicate, or misplaced sample {row.sample_id!r}"
            )
        target = analyze_latex(row.latex_raw)
        if (
            target.error
            or target.latex != row.latex_target
            or len(target.tokens) != row.token_count
            or row.tags != structure(target.tokens)
        ):
            raise ValueError(f"Inconsistent label or tags for {row.sample_id!r}")
        ids.add(row.sample_id)
        rows.append(row)
    return rows


def load_image(root: Path, row: Sample) -> Image.Image:
    path = safe_path(root, row.image_path)
    if sha256_file(path) != row.sha256:
        raise ValueError(f"Image SHA256 differs for {row.sample_id}")
    with Image.open(path) as opened:
        if opened.format != "PNG" or opened.size != (row.width, row.height):
            raise ValueError(f"Invalid canonical PNG for {row.sample_id}")
        return opened.copy()


def read_fingerprint(root: Path) -> dict:
    recorded = json.loads((root / "dataset_fingerprint.json").read_text())
    payload = {key: value for key, value in recorded.items() if key != "sha256"}
    if (
        sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        != recorded["sha256"]
    ):
        raise ValueError("Invalid dataset fingerprint")
    return recorded


def read_photo_test_fingerprint(root: Path) -> dict:
    """Photo-test annotations use their own freeze, not the CROHME fingerprint."""
    recorded = json.loads((root / "photo_test" / "fingerprint.json").read_text())
    payload = {key: value for key, value in recorded.items() if key != "sha256"}
    if (
        sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        != recorded["sha256"]
    ):
        raise ValueError("Invalid photo_test fingerprint")
    manifest = root / "manifests" / "photo_test.jsonl"
    if sha256_file(manifest) != recorded["manifest_sha256"]:
        raise ValueError("photo_test manifest differs from its freeze")
    return recorded | {"manifests": {"photo_test": recorded["manifest_sha256"]}}


def frozen_manifest(root: Path, split: str) -> tuple[dict, Path, list[Sample]]:
    if split not in (*SPLITS, "train25"):
        raise ValueError(f"Unknown split: {split}")
    if split == "photo_test":
        fingerprint = read_photo_test_fingerprint(root)
    else:
        fingerprint = read_fingerprint(root)
    path = root / "manifests" / f"{split}.jsonl"
    if sha256_file(path) != fingerprint["manifests"][split]:
        raise ValueError(f"Manifest differs from the freeze: {split}")
    return fingerprint, path, read_manifest(path, split)
