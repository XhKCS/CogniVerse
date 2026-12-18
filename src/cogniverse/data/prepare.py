"""Build the versioned CROHME manifests, canonical PNGs, and leakage audit."""

import argparse
import fcntl
import io
import json
import re
import shutil
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import yaml
from PIL import Image, ImageOps

from cogniverse.common.files import sha256_file, write_json, write_jsonl
from cogniverse.common.latex import NORMALIZER_VERSION, analyze_latex, structure
from cogniverse.common.schemas import OFFICIAL_TESTS, SPLITS, Sample
from cogniverse.data.sft import export_sft
from cogniverse.data.splits import (
    near_matches,
    resolve_exact,
    split_train,
    train_subset,
)

ARCHIVE_SHA = "e6404e6ae6db7d7d93a10c75f1edc3e6d81bda100f42a0a67a3944a0965a05ce"
INKML_SHA = "1faaeed5ee84573eba3efe0031eb2b0e3132acc2d8e0f9c2ca67b1040c8700c1"
CONTRACT_VERSION = "crohme-bttr-v1"
FOLDERS = dict(
    zip(("train", *OFFICIAL_TESTS), ("train", "2014", "2016", "2019"), strict=True)
)
SOURCE_ID = re.compile(r"[\w.-]{1,128}\Z", re.ASCII)
OUTPUTS = ("processed", "manifests", "sft", "audit", "dataset_fingerprint.json")


def validate_zip(archive: ZipFile) -> set[str]:
    names = set()
    for info in archive.infolist():
        name = info.filename
        parts = PurePosixPath(name)
        if parts.is_absolute() or ".." in parts.parts or "\\" in name or name in names:
            raise ValueError(f"Unsafe or duplicate ZIP member: {name!r}")
        names.add(name)
    return names


def official_writers(path: Path) -> tuple[dict[str, str], Counter]:
    if sha256_file(path) != INKML_SHA:
        raise ValueError("Unexpected official TrainINKML.zip SHA256")
    writers, counts = {}, Counter()
    with ZipFile(path) as archive:
        names = sorted(validate_zip(archive))
        for name in names:
            if not name.endswith(".inkml"):
                continue
            _, corpus, *_ = PurePosixPath(name).parts
            try:
                xml = ET.fromstring(archive.read(name))
            except ET.ParseError:
                counts["unparseable_xml"] += 1
                continue
            writer = next(
                (
                    element.text.strip()
                    for element in xml
                    if element.tag.endswith("}annotation")
                    and element.get("type") == "writer"
                    and element.text
                    and element.text.strip()
                ),
                "",
            )
            if not writer:
                counts["missing_writer"] += 1
                continue
            # Writer strings are corpus-local, and some include personal names.
            anonymous = sha256(f"{corpus}\0{writer.casefold()}".encode()).hexdigest()[
                :24
            ]
            writers[PurePosixPath(name).stem] = f"writer_{anonymous}"
            counts["writer_present"] += 1
    return writers, counts


def cosine_basis() -> np.ndarray:
    samples = np.arange(32) + 0.5
    basis = np.cos(np.pi * np.arange(8)[:, None] * samples / 32)
    basis[0] /= np.sqrt(2)
    return basis


DCT = cosine_basis()


def phash(image: Image.Image) -> str:
    pixels = np.asarray(
        image.resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float64
    )
    coefficients = (DCT @ pixels @ DCT.T).flatten()
    threshold = np.median(coefficients[1:])
    return (
        f"{int(''.join('1' if c > threshold else '0' for c in coefficients), 2):016x}"
    )


def read_images(
    source: Path,
    staging: Path,
    writers: dict[str, str],
    vocabulary: set[str],
) -> tuple[list[Sample], list[dict]]:
    rows, excluded = [], []
    with ZipFile(source) as archive:
        names = validate_zip(archive)
        for split, folder in FOLDERS.items():
            captions = archive.read(f"{folder}/caption.txt").decode().splitlines()
            expected_images = set()
            seen = set()
            for line_num, line in enumerate(captions, 1):
                parts = re.match(r"^(\S+)[ \t]+(.*)$", line)
                source_id = parts[1] if parts else ""
                try:
                    if (
                        not parts
                        or not SOURCE_ID.fullmatch(source_id)
                        or source_id in {".", ".."}
                    ):
                        raise ValueError("malformed caption or unsafe sample ID")
                    if source_id in seen:
                        raise ValueError("duplicate caption ID")
                    seen.add(source_id)
                    raw = parts[2]
                    entry = f"{folder}/{source_id}.bmp"
                    expected_images.add(entry)
                    analysis = analyze_latex(raw)
                    if analysis.error:
                        raise ValueError(f"invalid ground truth: {analysis.error}")
                    if split == "train" and (unknown := set(raw.split()) - vocabulary):
                        raise ValueError(
                            f"out-of-vocabulary training symbols: {sorted(unknown)}"
                        )
                    with Image.open(io.BytesIO(archive.read(entry))) as original:
                        if original.format != "BMP" or original.mode != "L":
                            raise ValueError("expected a grayscale BMP")
                        image = ImageOps.invert(original)
                    payload = io.BytesIO()
                    image.save(payload, "PNG", compress_level=6)
                    png = payload.getvalue()
                    sample_id = f"crohme_{'officialtrain' if split == 'train' else split}_{source_id}"
                    path = (
                        staging
                        / "processed"
                        / "images"
                        / sample_id.split("_")[1]
                        / f"{sample_id}.png"
                    )
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(png)
                    writer = writers.get(source_id) if split == "train" else None
                    pixel_sha = sha256(
                        f"L:{image.width}x{image.height}\0".encode() + image.tobytes()
                    ).hexdigest()
                    rows.append(
                        Sample(
                            sample_id,
                            "crohme_bttr",
                            source_id,
                            split,
                            path.relative_to(staging).as_posix(),
                            raw,
                            analysis.latex,
                            image.width,
                            image.height,
                            sha256(png).hexdigest(),
                            pixel_sha,
                            phash(image),
                            writer or sample_id,
                            writer,
                            structure(analysis.tokens),
                            len(analysis.tokens),
                        )
                    )
                except (KeyError, OSError, ValueError) as exc:
                    excluded.append(
                        {
                            "split": split,
                            "source_id": source_id,
                            "caption_line": line_num,
                            "reason": str(exc),
                        }
                    )
            for name in sorted(names - expected_images):
                if name.startswith(folder + "/") and name.endswith(".bmp"):
                    excluded.append(
                        {
                            "split": split,
                            "source_id": PurePosixPath(name).stem,
                            "reason": "unlabeled_image",
                        }
                    )
    return rows, excluded


def apply_review(
    rows: list[Sample], candidates: list[dict], review_path: Path | None
) -> tuple[list[Sample], list[dict]]:
    if review_path is None:
        return rows, []
    decisions = json.loads(review_path.read_text())
    confirmed = []
    matches = {record["review_id"]: record for record in candidates}
    for request in decisions:
        matched = matches.get(request["review_id"])
        decision = request["decision"]
        if (
            matched is None
            or matched["decision"] != "pending_review"
            or decision not in {"distinct", "duplicate"}
        ):
            raise ValueError(
                "Review entry is unknown, repeated, or has an invalid decision"
            )
        matched["decision"] = decision
        if decision == "duplicate":
            confirmed.append(matched)
    # Retain val for calibration and all official tests. Remove the corresponding train image only.
    removed = {
        sid
        for match in confirmed
        for sid, split in zip(match["sample_ids"], match["splits"], strict=True)
        if split == "train"
        or (split == "val" and set(match["splits"]).intersection(OFFICIAL_TESTS))
    }
    return [row for row in rows if row.sample_id not in removed], [
        {"sample_id": sid, "reason": "confirmed_near_duplicate"}
        for sid in sorted(removed)
    ]


def split_paths(staging: Path, rows: list[Sample]) -> list[Sample]:
    moved = []
    for sample in rows:
        source = staging / sample.image_path
        dest = staging / "processed" / "images" / sample.split / source.name
        if source != dest:
            dest.parent.mkdir(parents=True, exist_ok=True)
            source.rename(dest)
        moved.append(replace(sample, image_path=dest.relative_to(staging).as_posix()))
    return moved


def build(args: argparse.Namespace, staging: Path) -> dict:
    if sha256_file(args.archive) != ARCHIVE_SHA:
        raise ValueError("Unexpected BTTR data.zip SHA256")
    writers, metadata = official_writers(args.writer_inkml)
    dictionary = set(args.dictionary.read_text().splitlines())
    rows, malformed = read_images(args.archive, staging, writers, dictionary)
    kept, conflicts = resolve_exact(rows)
    train, val = split_train([row for row in kept if row.split == "train"], args.seed)
    assigned = split_paths(
        staging, train + val + [row for row in kept if row.split != "train"]
    )
    near = near_matches(assigned)
    assigned, reviewed_exclusions = apply_review(assigned, near, args.review)
    batches = {
        split: sorted(
            (row for row in assigned if row.split == split),
            key=lambda row: row.sample_id,
        )
        for split in SPLITS
    }
    batches["train25"] = train_subset(batches["train"], args.seed)
    active_paths = {row.image_path for row in assigned}
    for path in (staging / "processed" / "images").rglob("*.png"):
        if path.relative_to(staging).as_posix() not in active_paths:
            path.unlink()
    manifests = staging / "manifests"
    manifests.mkdir()
    for split, samples in batches.items():
        write_jsonl(
            manifests / f"{split}.jsonl", (asdict(sample) for sample in samples)
        )
    prompt = yaml.safe_load(args.vlm_config.read_text())["prompt"]
    export_sft(staging, batches, prompt)
    audits = staging / "audit"
    audits.mkdir()
    write_jsonl(audits / "malformed.jsonl", malformed)
    write_jsonl(audits / "exact_conflicts.jsonl", conflicts)
    write_jsonl(audits / "near_candidates.jsonl", near)
    write_jsonl(audits / "reviewed_exclusions.jsonl", reviewed_exclusions)
    summary = {
        "contract": CONTRACT_VERSION,
        "archive_sha256": ARCHIVE_SHA,
        "writer_source_sha256": INKML_SHA,
        "split_seed": args.seed,
        "normalizer": NORMALIZER_VERSION,
        "source_counts": dict(Counter(row.split for row in rows)),
        "counts": {split: len(samples) for split, samples in batches.items()},
        "writer_metadata": dict(metadata),
        "known_writer_counts": {
            split: sum(row.writer_id is not None for row in batches[split])
            for split in ("train", "val")
        },
        "distinct_writer_counts": {
            split: len({row.writer_id for row in batches[split] if row.writer_id})
            for split in ("train", "val")
        },
        "malformed": len(malformed),
        "exact_conflicts": dict(Counter(row["decision"] for row in conflicts)),
        "exact_excluded_train_ids": sorted(
            {row.sample_id for row in rows} - {row.sample_id for row in kept}
        ),
        "near_count": len(near),
        "near_by_pair": dict(Counter("/".join(sorted(row["splits"])) for row in near)),
        "near_by_distance": dict(Counter(row["distance"] for row in near)),
        "near_pending": sum(row["decision"] == "pending_review" for row in near),
        "reviewed_exclusions": len(reviewed_exclusions),
        "split_status": {split: "PASS" for split in ("train", "val", *OFFICIAL_TESTS)}
        | {split: "NOT_RUN_NO_PHOTOS" for split in ("photo_dev", "photo_test")},
        "tag_counts": {
            split: dict(Counter(tag for row in samples for tag in row.tags))
            for split, samples in batches.items()
        },
        "length_counts": {
            split: dict(Counter(row.token_count for row in samples))
            for split, samples in batches.items()
        },
    }
    write_json(audits / "data_audit.json", summary)
    fingerprint = {
        "contract": CONTRACT_VERSION,
        "normalizer": NORMALIZER_VERSION,
        "archive_sha256": ARCHIVE_SHA,
        "writer_source_sha256": INKML_SHA,
        "seed": args.seed,
        "manifests": {
            split: sha256_file(manifests / f"{split}.jsonl") for split in batches
        },
        "sft": {
            file.name: sha256_file(file)
            for file in sorted((staging / "sft").glob("*.json"))
        },
        "vocabulary_sha256": sha256_file(args.dictionary),
        "near_review_sha256": sha256_file(args.review) if args.review else None,
    }
    fingerprint["sha256"] = sha256(
        json.dumps(fingerprint, sort_keys=True).encode()
    ).hexdigest()
    write_json(staging / "dataset_fingerprint.json", fingerprint)
    return summary


def _is_photo_test_extra(name: str, relative: Path) -> bool:
    """Internal real-photo artifacts coexist with generated CROHME outputs."""
    return (
        name == "processed"
        and len(relative.parts) >= 2
        and relative.parts[0] == "images"
        and relative.parts[1] == "photo_test"
    ) or (name == "manifests" and relative == Path("photo_test.jsonl"))


def same_output(left: Path, right: Path, name: str | None = None) -> bool:
    if left.is_symlink() or right.is_symlink():
        return False
    if left.is_file() and right.is_file():
        return sha256_file(left) == sha256_file(right)
    if not left.is_dir() or not right.is_dir():
        return False
    left_paths = {item.relative_to(left) for item in left.rglob("*")}
    right_paths = {item.relative_to(right) for item in right.rglob("*")}
    if name is not None:
        left_paths = {
            path for path in left_paths if not _is_photo_test_extra(name, path)
        }
        right_paths = {
            path for path in right_paths if not _is_photo_test_extra(name, path)
        }
    return left_paths == right_paths and all(
        not (left / relative).is_symlink()
        and (
            (left / relative).is_dir()
            if (right / relative).is_dir()
            else (left / relative).is_file()
            and sha256_file(left / relative) == sha256_file(right / relative)
        )
        for relative in right_paths
    )


def _conflicting_existing(target: Path, generated: Path, name: str) -> bool:
    """Return True when target contains generated files other than photo_test extras."""
    if not target.exists():
        return False
    if target.is_symlink() or not target.is_dir() or not generated.is_dir():
        return True
    return any(
        not _is_photo_test_extra(name, item.relative_to(target))
        for item in target.rglob("*")
        if item.is_file()
    )


def _merge_move(source: Path, target: Path, name: str, prefix: Path = Path()) -> None:
    for child in source.iterdir():
        relative = prefix / child.name
        if _is_photo_test_extra(name, relative):
            continue
        destination = target / child.name
        if child.is_dir():
            if destination.exists() and (destination.is_symlink() or not destination.is_dir()):
                raise ValueError(f"Unexpected existing output: {destination}")
            destination.mkdir(parents=True, exist_ok=True)
            _merge_move(child, destination, name, relative)
        else:
            if destination.exists():
                if (
                    destination.is_file()
                    and not destination.is_symlink()
                    and sha256_file(destination) == sha256_file(child)
                ):
                    child.unlink()
                    continue
                raise ValueError(f"Unexpected existing output: {destination}")
            child.rename(destination)
    shutil.rmtree(source)


def publish_dataset(root: Path, staging: Path) -> None:
    frozen = (root / OUTPUTS[-1]).exists()
    pending = []
    for name in OUTPUTS:
        target, generated = root / name, staging / name
        if same_output(target, generated, name):
            continue
        if (
            frozen
            or target.is_symlink()
            or _conflicting_existing(target, generated, name)
        ):
            raise ValueError(
                f"Dataset output differs from generated freeze: {target}. Choose a new --data-root."
            )
        pending.append(name)
    # Publish the fingerprint last, so a retry can reuse identical parts of an interrupted publish.
    for name in pending:
        target = root / name
        generated = staging / name
        if generated.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            _merge_move(generated, target, name)
        else:
            if target.is_dir():
                target.rmdir()
            generated.rename(target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive", type=Path, default=Path("third_party/BTTR/data.zip")
    )
    parser.add_argument(
        "--dictionary",
        type=Path,
        default=Path("third_party/BTTR/bttr/datamodule/dictionary.txt"),
    )
    parser.add_argument(
        "--writer-inkml", type=Path, default=Path("data/raw/crohme2013-train-inkml.zip")
    )
    parser.add_argument(
        "--vlm-config", type=Path, default=Path("configs/vlm_zero.yaml")
    )
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument(
        "--review", type=Path, default=Path("configs/crohme_near_review.json")
    )
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    args.data_root.mkdir(parents=True, exist_ok=True)
    with (args.data_root / ".prepare.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with TemporaryDirectory(prefix=".prepare-", dir=args.data_root) as temp:
            staging = Path(temp)
            summary = build(args, staging)
            publish_dataset(args.data_root, staging)
    print(
        json.dumps(
            {
                field: summary[field]
                for field in ("counts", "malformed", "exact_conflicts", "near_pending")
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
