#!/usr/bin/env python3
"""Import 490 handwritten photos named by formula number into photo_test.

Usage:
  PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/import_photo_test_490.py \
      --zip member1.zip --zip member2.zip ... --zip member7.zip

  # or an already-extracted directory:
  ... --images-dir /path/to/all/images

The script validates that every number 1..490 has exactly one image, writes
canonical PNGs and a separate frozen manifest/fingerprint.  It does not touch
the Phase 1 CROHME fingerprint.
"""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
import zipfile
from collections import Counter
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageOps

from cogniverse.common.files import sha256_file, write_json, write_jsonl
from cogniverse.common.latex import analyze_latex, structure
from cogniverse.data.prepare import phash

ROOT = Path(__file__).resolve().parents[1]
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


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
            raise ValueError(f"duplicate image number {number}: {found[number]} and {path}")
        found[number] = path
    return found


def pixel_sha(image: Image.Image) -> str:
    return sha256(
        f"{image.mode}:{image.width}x{image.height}\0".encode() + image.tobytes()
    ).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", action="append", default=[], type=Path)
    parser.add_argument("--images-dir", type=Path)
    parser.add_argument("--data-root", type=Path, default=ROOT / "data")
    parser.add_argument("--formulas", type=Path, default=ROOT / "data/photo_test/formulas_490.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if bool(args.zip) == bool(args.images_dir):
        parser.error("provide either --zip (repeatable) or --images-dir, not both")
    manifest_path = args.data_root / "manifests" / "photo_test.jsonl"
    if manifest_path.exists() and manifest_path.stat().st_size and not args.overwrite:
        raise SystemExit(f"{manifest_path} exists; pass --overwrite to replace it")

    payload = json.loads(args.formulas.read_text(encoding="utf-8"))
    formulas = {row["number"]: row for row in payload["formulas"]}
    if len(formulas) != 490 or set(formulas) != set(range(1, 491)):
        raise SystemExit("formulas_490.json must contain exactly numbers 1..490")

    temporary: tempfile.TemporaryDirectory | None = None
    if args.zip:
        temporary = tempfile.TemporaryDirectory(prefix="cogniverse-photo490-")
        image_root = Path(temporary.name)
        for archive in args.zip:
            safe_extract(archive, image_root)
    else:
        image_root = args.images_dir
    images = image_index(image_root)
    expected = set(range(1, 491))
    missing = sorted(expected - set(images))
    extra = sorted(set(images) - expected)
    if missing or extra:
        raise SystemExit(f"missing={missing[:10]} (n={len(missing)}), extra={extra[:10]} (n={len(extra)})")

    output_dir = args.data_root / "processed" / "images" / "photo_test"
    output_dir.mkdir(parents=True, exist_ok=True)
    records = []
    writers = Counter()
    for number in range(1, 491):
        formula = formulas[number]
        latex = formula["latex"]
        analysis = analyze_latex(latex)
        if analysis.error:
            raise SystemExit(f"invalid formula {number}: {analysis.error}")
        with Image.open(images[number]) as opened:
            image = ImageOps.exif_transpose(opened).convert("RGB")
        sample_id = f"photo_test_{number:04d}"
        target = output_dir / f"{sample_id}.png"
        image.save(target, format="PNG", optimize=False)
        with Image.open(target) as reopened:
            canonical = reopened.convert("RGB")
        member = formula["member"]
        writer_id = f"member{member}"
        writers[writer_id] += 1
        records.append(
            {
                "sample_id": sample_id,
                "source": "photo_test",
                "source_id": f"formula-{number:03d}",
                "split": "photo_test",
                "image_path": target.relative_to(args.data_root).as_posix(),
                "latex_raw": latex,
                "latex_target": analysis.latex,
                "width": canonical.width,
                "height": canonical.height,
                "sha256": sha256_file(target),
                "pixel_sha256": pixel_sha(canonical),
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
    print(
        json.dumps(
            {
                "manifest": str(manifest_path),
                "count": len(records),
                "writers": dict(sorted(writers.items())),
                "manifest_sha256": fingerprint["manifest_sha256"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if temporary is not None:
        temporary.cleanup()


if __name__ == "__main__":
    main()
