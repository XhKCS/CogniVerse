"""Inspect the upstream CROHME archive without modifying or extracting it."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from zipfile import ZipFile

SPLITS = ("train", "2014", "2016", "2019")


def read_captions(archive: ZipFile, split: str) -> list[tuple[str, str]]:
    rows = []
    for line in archive.read(f"{split}/caption.txt").decode("utf-8").splitlines():
        sample_id, latex = line.split(maxsplit=1)
        rows.append((sample_id, latex))
    return rows


def sample_train(archive: ZipFile, count: int, seed: int) -> list[tuple[str, str]]:
    return Random(seed).sample(sorted(read_captions(archive, "train")), count)


def inspect_archive(path: Path, dictionary: Path) -> dict:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    vocabulary = set(dictionary.read_text(encoding="utf-8").splitlines())
    with ZipFile(path) as archive:
        corrupt_member = archive.testzip()
        names = Counter(archive.namelist())
        splits = {}
        valid = corrupt_member is None and max(names.values(), default=0) == 1
        for split in SPLITS:
            captions = read_captions(archive, split)
            ids = Counter(sample_id for sample_id, _ in captions)
            images = {
                Path(name).stem
                for name in names
                if name.startswith(split + "/") and name.endswith(".bmp")
            }
            missing = ids.keys() - images
            extras = images - ids.keys()
            duplicates = sum(count - 1 for count in ids.values())
            splits[split] = {
                "captions": len(captions),
                "bmp_images": len(images),
                "duplicate_caption_ids": duplicates,
                "missing_images": len(missing),
                "unlabeled_images": len(extras),
            }
            valid = valid and not (missing or extras or duplicates)
            if split == "train":
                train_tokens = {
                    token for _, latex in captions for token in latex.split()
                }
                splits[split]["tokens_outside_bttr_vocabulary"] = sorted(
                    train_tokens - vocabulary
                )
        return {
            "archive": str(path),
            "bytes": path.stat().st_size,
            "sha256": digest.hexdigest(),
            "crc_pass": corrupt_member is None,
            "duplicate_zip_members": sum(count - 1 for count in names.values()),
            "non_split_metadata_members": sum(
                name.split("/", 1)[0] not in SPLITS for name in names
            ),
            "contains_pickle": any(
                Path(name).suffix.lower() in {".pkl", ".pickle"} for name in names
            ),
            "dictionary_tokens_excluding_specials": len(vocabulary),
            "splits": splits,
            "status": "PASS" if valid else "FAIL",
        }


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
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = inspect_archive(args.archive, args.dictionary)
    output = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8")
    print(output, end="")
    raise SystemExit(report["status"] != "PASS")


if __name__ == "__main__":
    main()
