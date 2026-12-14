#!/usr/bin/env python3
"""Import the 210 test-only handwritten photos into an isolated data root.

The original 490-item ``photo_test`` freeze is deliberately left untouched.
This importer writes a second, independent root:

  data/photo_test/testonly_210/data_root/
    manifests/photo_test.jsonl
    photo_test/fingerprint.json
    processed/images/photo_test/photo_test_210_0001.png ...

Using a separate root keeps the repository-wide CROHME fingerprint and the
existing 490-item photo_test fingerprint unchanged.  The evaluator's
``--data-root`` points at this root, while the logical split stays
``photo_test`` so the existing runner/scorer contracts are reused.

Expected inputs:
  - data/photo_test/testonly_210/formulas.json
  - one or more ZIPs under
    data/photo_test/testonly_210/testonly_210_photo_zips/
    with images named ``1`` ... ``210`` (PNG/JPG/JPEG/WEBP).

Usage:
  PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/import_photo_test_210.py
  # optional explicit archives:
  ... scripts/import_photo_test_210.py --zip a.zip --zip b.zip
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
import zipfile
from collections import Counter
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageOps

from cogniverse.common.files import read_jsonl, sha256_file, write_json, write_jsonl
from cogniverse.common.latex import analyze_latex, structure
from cogniverse.data.prepare import phash

ROOT = Path(__file__).resolve().parents[1]
FORMULAS = ROOT / "data/photo_test/testonly_210/formulas.json"
ZIP_DIR = ROOT / "data/photo_test/testonly_210/testonly_210_photo_zips"
DATA_ROOT = ROOT / "data/photo_test/testonly_210/data_root"
AUDIT_PATH = ROOT / "reports/phase5/photo_test_210_import.json"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
EXPECTED = set(range(1, 211))
ADAPTER = ROOT.parent / "cv_bundle" / "manifests"


def safe_extract(archive: Path, target: Path) -> None:
    with zipfile.ZipFile(archive) as file:
        for info in file.infolist():
            name = info.filename
            path = Path(name)
            if path.is_absolute() or ".." in path.parts or "\\" in name:
                raise ValueError(f"unsafe ZIP member: {name}")
            if info.is_dir():
                continue
            destination = target / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            with file.open(info) as source, destination.open("wb") as output:
                shutil.copyfileobj(source, output)


def image_index(root: Path) -> dict[int, Path]:
    found: dict[int, Path] = {}
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        try:
            number = int(path.stem)
        except ValueError:
            continue
        if number in found:
            raise ValueError(
                f"duplicate image number {number}: {found[number]} and {path}"
            )
        found[number] = path
    return found


def pixel_sha(image: Image.Image) -> str:
    return sha256(
        f"{image.mode}:{image.width}x{image.height}\0".encode() + image.tobytes()
    ).hexdigest()


def to_rgb(image: Image.Image) -> Image.Image:
    """Apply EXIF orientation and flatten transparency onto white paper."""
    image = ImageOps.exif_transpose(image)
    if image.mode in {"RGBA", "LA"} or "transparency" in image.info:
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def read_gz_jsonl(path: Path) -> list[dict]:
    import gzip

    with gzip.open(path, "rt", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def canonical_labels(path: Path, key: str) -> set[str]:
    return {analyze_latex(row[key]).latex for row in read_jsonl(path)}


def label_overlap(labels: set[str]) -> dict:
    result: dict[str, int | None] = {}
    sources = {
        "adapter_train": (ADAPTER / "train.jsonl.gz", "gt"),
        "adapter_val": (ADAPTER / "val.jsonl.gz", "gt"),
        "adapter_dev_prompt": (ADAPTER / "dev_prompt.jsonl.gz", "gt"),
        "repo_train": (ROOT / "data/manifests/train.jsonl", "latex_target"),
        "repo_val": (ROOT / "data/manifests/val.jsonl", "latex_target"),
    }
    for name, (path, key) in sources.items():
        if not path.is_file():
            result[name] = None
        elif path.suffix == ".gz":
            other = {analyze_latex(row[key]).latex for row in read_gz_jsonl(path)}
            result[name] = len(labels & other)
        else:
            result[name] = len(labels & canonical_labels(path, key))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", action="append", default=[], type=Path)
    parser.add_argument("--formulas", type=Path, default=FORMULAS)
    parser.add_argument("--data-root", type=Path, default=DATA_ROOT)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    manifest_path = args.data_root / "manifests" / "photo_test.jsonl"
    if manifest_path.exists() and not args.overwrite:
        raise SystemExit(f"{manifest_path} exists; pass --overwrite to replace it")

    payload = json.loads(args.formulas.read_text(encoding="utf-8"))
    formulas = {row["number"]: row for row in payload["formulas"]}
    if len(formulas) != 210 or set(formulas) != EXPECTED:
        raise SystemExit("formulas.json must contain exactly numbers 1..210")
    if len({row["latex"] for row in formulas.values()}) != 210:
        raise SystemExit("formulas.json contains duplicate LaTeX labels")
    expected_hash = payload.get("manifest_sha256")
    calculated_hash = hashlib.sha256(
        json.dumps(payload["formulas"], ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    if expected_hash != calculated_hash:
        raise SystemExit("formulas.json manifest_sha256 is inconsistent")

    archives = args.zip or sorted(ZIP_DIR.glob("*.zip"))
    if not archives:
        raise SystemExit(f"no ZIP archives found under {ZIP_DIR}")
    for archive in archives:
        if not archive.is_file():
            raise SystemExit(f"missing archive: {archive}")

    with tempfile.TemporaryDirectory(prefix="cogniverse-photo210-") as temporary:
        image_root = Path(temporary)
        for archive in archives:
            safe_extract(archive, image_root)
        images = image_index(image_root)
        missing = sorted(EXPECTED - set(images))
        extra = sorted(set(images) - EXPECTED)
        if missing or extra:
            raise SystemExit(
                f"missing={missing[:10]} (n={len(missing)}), "
                f"extra={extra[:10]} (n={len(extra)})"
            )

        output_dir = args.data_root / "processed" / "images" / "photo_test"
        output_dir.mkdir(parents=True, exist_ok=True)
        records: list[dict] = []
        raw_pixel_hashes: dict[str, int] = {}
        writers = Counter()
        dimensions: list[tuple[int, int]] = []
        for number in range(1, 211):
            formula = formulas[number]
            source = images[number]
            analysis = analyze_latex(formula["latex"])
            if analysis.error:
                raise SystemExit(f"invalid formula {number}: {analysis.error}")
            if len(analysis.tokens) != formula["token_count"]:
                raise SystemExit(f"token count mismatch for formula {number}")
            if structure(analysis.tokens) != formula["tags"]:
                raise SystemExit(f"tag mismatch for formula {number}")

            with Image.open(source) as opened:
                opened.load()
                image = to_rgb(opened)
            sample_id = f"photo_test_210_{number:04d}"
            target = output_dir / f"{sample_id}.png"
            image.save(target, format="PNG", optimize=False)
            with Image.open(target) as reopened:
                canonical = reopened.convert("RGB")
            raw_pixel = pixel_sha(canonical)
            if raw_pixel in raw_pixel_hashes:
                raise SystemExit(
                    f"duplicate image content: formulas {raw_pixel_hashes[raw_pixel]} "
                    f"and {number}"
                )
            raw_pixel_hashes[raw_pixel] = number
            dimensions.append((canonical.width, canonical.height))
            member = int(formula["member"])
            writer_id = f"member{member}"
            writers[writer_id] += 1
            records.append(
                {
                    "sample_id": sample_id,
                    "source": "photo_test_210",
                    "source_id": f"testonly-210-{number:03d}",
                    "split": "photo_test",
                    "image_path": target.relative_to(args.data_root).as_posix(),
                    "latex_raw": formula["latex"],
                    "latex_target": analysis.latex,
                    "width": canonical.width,
                    "height": canonical.height,
                    "sha256": sha256_file(target),
                    "pixel_sha256": raw_pixel,
                    "phash": phash(canonical.convert("L")),
                    "group_id": f"writer:{writer_id}",
                    "writer_id": writer_id,
                    "tags": structure(analysis.tokens),
                    "token_count": len(analysis.tokens),
                }
            )

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    write_jsonl(manifest_path, records)
    fingerprint_payload = {
        "schema": "cogniverse-photo-test-v1",
        "contract": "photo-test-manifest-v1",
        "manifest": "manifests/photo_test.jsonl",
        "manifest_sha256": sha256_file(manifest_path),
        "count": len(records),
        "writers": dict(sorted(writers.items())),
        "created_at": datetime.now(UTC).isoformat(),
    }
    fingerprint = fingerprint_payload | {
        "sha256": sha256(
            json.dumps(fingerprint_payload, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
    }
    (args.data_root / "photo_test").mkdir(parents=True, exist_ok=True)
    write_json(args.data_root / "photo_test" / "fingerprint.json", fingerprint)

    labels = {row["latex_target"] for row in records}
    old_records = list(read_jsonl(ROOT / "data/manifests/photo_test.jsonl"))
    old_images = {
        row["pixel_sha256"]: row["sample_id"]
        for row in old_records
        if row.get("pixel_sha256")
    }
    old_labels = {
        analyze_latex(row["latex_target"]).latex for row in old_records
    }
    cross_duplicates = sorted(
        row["sample_id"] for row in records if row["pixel_sha256"] in old_images
    )
    overlap = label_overlap(labels)
    audit = {
        "schema": "cogniverse-photo-test-210-import-v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "formulas": str(args.formulas.relative_to(ROOT)),
        "formulas_sha256": sha256_file(args.formulas),
        "formulas_manifest_sha256": expected_hash,
        "archives": {
            archive.name: sha256_file(archive) for archive in archives
        },
        "data_root": str(args.data_root.relative_to(ROOT)),
        "manifest": str(manifest_path.relative_to(ROOT)),
        "manifest_sha256": fingerprint["manifest_sha256"],
        "fingerprint_sha256": fingerprint["sha256"],
        "count": len(records),
        "writers": dict(sorted(writers.items())),
        "categories": dict(
            sorted(Counter(formulas[n]["category"] for n in range(1, 211)).items())
        ),
        "member_counts": dict(
            sorted(Counter(formulas[n]["member"] for n in range(1, 211)).items())
        ),
        "dimensions": {
            "min_width": min(width for width, _ in dimensions),
            "max_width": max(width for width, _ in dimensions),
            "min_height": min(height for _, height in dimensions),
            "max_height": max(height for _, height in dimensions),
        },
        "checks": {
            "every_number_1_to_210_once": True,
            "all_images_decode": True,
            "all_canonical_png": all(
                (args.data_root / row["image_path"]).suffix == ".png"
                for row in records
            ),
            "unique_image_content_within_210": True,
            "no_image_content_duplicate_with_490": not cross_duplicates,
            "unique_formula_labels": len(labels) == 210,
            "label_overlap_with_490": len(labels & old_labels),
            **{f"label_overlap_with_{key}": value for key, value in overlap.items()},
        },
        "cross_duplicate_sample_ids": cross_duplicates,
        "note": (
            "Logical split is photo_test, but this is an isolated data root. "
            "The existing 490-item manifest and fingerprint are not modified."
        ),
    }
    if any(
        value is False
        for value in audit["checks"].values()
        if isinstance(value, bool)
    ) or any(
        value not in (0, None)
        for key, value in audit["checks"].items()
        if key.startswith("label_overlap_with_") or key == "label_overlap_with_490"
    ):
        AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
        write_json(AUDIT_PATH, audit)
        raise SystemExit(f"import audit failed; see {AUDIT_PATH}")
    AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    write_json(AUDIT_PATH, audit)
    print(json.dumps(
        {
            "manifest": str(manifest_path),
            "count": len(records),
            "writers": dict(sorted(writers.items())),
            "manifest_sha256": fingerprint["manifest_sha256"],
            "audit": str(AUDIT_PATH),
            "checks": audit["checks"],
        },
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
