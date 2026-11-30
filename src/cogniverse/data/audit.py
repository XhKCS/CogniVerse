"""Verify a frozen dataset and generate statistics and local visual review sheets."""

import argparse
import json
import textwrap
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random

import yaml
from PIL import Image, ImageDraw, ImageFont

from cogniverse.common.files import read_jsonl, safe_path, sha256_file, write_json
from cogniverse.common.schemas import OFFICIAL_TESTS, SPLITS, Sample
from cogniverse.data.manifest import frozen_manifest, load_image
from cogniverse.data.sft import check_sft
from cogniverse.data.splits import exact_matches


def verify(root: Path, config: Path) -> tuple[dict, dict[str, list[Sample]]]:
    batches = {split: frozen_manifest(root, split)[2] for split in (*SPLITS, "train25")}
    fingerprint = frozen_manifest(root, "val")[0]
    ids = {
        split: {row.sample_id: row for row in rows} for split, rows in batches.items()
    }
    if any(ids["train"].get(sid) != row for sid, row in ids["train25"].items()):
        raise ValueError("train25 diverges from train")
    rows = [row for split in SPLITS for row in batches[split]]
    if len({row.sample_id for row in rows}) != len(rows):
        raise ValueError("Duplicate identifiers across canonical manifests")
    for field in ("source_id", "sha256", "pixel_sha256", "group_id", "writer_id"):
        grouped = [row for row in rows if getattr(row, field) is not None]
        for left, right in exact_matches(grouped, field):
            if left.split != right.split and not (
                {left.split, right.split} <= set(OFFICIAL_TESTS)
            ):
                raise ValueError(
                    f"Cross-split {field} conflict: {left.sample_id}, {right.sample_id}"
                )
    for row in rows:
        image = load_image(root, row)
        pixels = sha256(
            f"{image.mode}:{image.width}x{image.height}\0".encode() + image.tobytes()
        ).hexdigest()
        if row.pixel_sha256 != pixels:
            raise ValueError(f"Pixel hash mismatch for {row.sample_id}")
    check_sft(root, batches, yaml.safe_load(config.read_text())["prompt"])
    for file, checksum in fingerprint["sft"].items():
        if sha256_file(safe_path(root / "sft", file)) != checksum:
            raise ValueError(f"SFT file differs from freeze: {file}")
    near = list(read_jsonl(root / "audit/near_candidates.jsonl"))
    audit = json.loads((root / "audit/data_audit.json").read_text())
    if audit["counts"] != {split: len(rows) for split, rows in batches.items()}:
        raise ValueError("Audit counts differ from manifests")
    return audit | {
        "checked_images": len(rows),
        "dataset_sha256": fingerprint["sha256"],
        "near_review_status": dict(Counter(row["decision"] for row in near)),
        "verification_status": "PASS",
    }, batches


def sheets(
    root: Path, output: Path, batches: dict[str, list[Sample]], seed: int
) -> None:
    output.mkdir(parents=True, exist_ok=True)
    rows = {row.sample_id: row for batch in batches.values() for row in batch}
    rng = Random(seed)
    font = ImageFont.load_default(size=16)

    def panel(canvas: Image.Image, sample: Sample, x: int, y: int, title: str) -> None:
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((x + 2, y + 2, x + 647, y + 180), outline="#aeb7c3")
        draw.text((x + 12, y + 9), title, fill="#17263a", font=font)
        image = load_image(root, sample).convert("RGB")
        image.thumbnail((618, 95))
        canvas.paste(image, (x + 12, y + 32))
        label = "\n".join(textwrap.wrap(sample.latex_target, width=79))
        draw.multiline_text(
            (x + 12, y + 125), label, fill="#17263a", font=font, spacing=2
        )

    manifest = []
    for split in ("train", "val"):
        page = Image.new("RGB", (1300, 920), "white")
        for index, row in enumerate(rng.sample(batches[split], 10), 1):
            manifest.append(
                {"split": split, "number": index, "sample_id": row.sample_id}
            )
            panel(
                page,
                row,
                (index - 1) % 2 * 650,
                (index - 1) // 2 * 184,
                f"{split} {index:02d} · {row.source_id}",
            )
        page.save(output / f"{split}_preview.png")
    write_json(output / "preview_ids.json", manifest)
    candidates = list(read_jsonl(root / "audit/near_candidates.jsonl"))
    for start in range(0, len(candidates), 5):
        page = Image.new("RGB", (1300, min(5, len(candidates) - start) * 184), "white")
        for index, candidate in enumerate(candidates[start : start + 5]):
            for side, sid in enumerate(candidate["sample_ids"]):
                if sid in rows:
                    row = rows[sid]
                    panel(
                        page,
                        row,
                        side * 650,
                        index * 184,
                        f"{start + index + 1} · {row.split} · {row.source_id} · pHash {candidate['distance']}",
                    )
        page.save(output / f"near_{start // 5 + 1}.png")


def plots(output: Path, audit: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["svg.hashsalt"] = audit["dataset_sha256"]
    splits = ("train", "val", *OFFICIAL_TESTS)
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    for split in splits:
        counts = sorted((int(k), v) for k, v in audit["length_counts"][split].items())
        total = audit["counts"][split]
        ax.plot([x for x, _ in counts], [y / total for _, y in counts], label=split)
    ax.set(
        xlabel="Normalized formula tokens",
        ylabel="Fraction of split",
        title="CROHME label lengths",
    )
    ax.legend()
    fig.savefig(output / "label_lengths.svg", metadata={"Date": None})
    plt.close(fig)
    tags = sorted({tag for split in splits for tag in audit["tag_counts"][split]})
    fig, ax = plt.subplots(figsize=(9, 4.5), layout="constrained")
    for index, split in enumerate(splits):
        total = audit["counts"][split]
        ax.bar(
            [x + index * 0.16 for x in range(len(tags))],
            [audit["tag_counts"][split].get(tag, 0) / total for tag in tags],
            width=0.16,
            label=split,
        )
    ax.set_xticks([x + 0.32 for x in range(len(tags))], tags, rotation=18)
    ax.set(ylabel="Fraction of split", title="CROHME formula structures")
    ax.legend()
    fig.savefig(output / "label_structures.svg", metadata={"Date": None})
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--report-dir", type=Path, default=Path("reports"))
    parser.add_argument(
        "--preview-dir", type=Path, default=Path(".cache/phase1/review")
    )
    parser.add_argument(
        "--vlm-config", type=Path, default=Path("configs/vlm_zero.yaml")
    )
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    audit, batches = verify(args.data_root, args.vlm_config)
    args.report_dir.mkdir(parents=True, exist_ok=True)
    write_json(args.report_dir / "data_audit.json", audit)
    plots(args.report_dir, audit)
    sheets(args.data_root, args.preview_dir, batches, args.seed)
    print(
        json.dumps(
            {
                key: audit[key]
                for key in (
                    "dataset_sha256",
                    "checked_images",
                    "counts",
                    "near_review_status",
                )
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
