"""LLaMA-Factory ShareGPT export and consistency checks."""

import json
from pathlib import Path

from cogniverse.common.files import safe_path, write_json
from cogniverse.common.schemas import Sample

SFT_SPLITS = {"train": "crohme_train", "val": "crohme_val", "train25": "crohme_train25"}


def render_row(sample: Sample, prompt: str) -> dict:
    return {
        "conversations": [
            {"from": "human", "value": "<image>" + prompt},
            {"from": "gpt", "value": sample.latex_target},
        ],
        "images": [sample.image_path],
    }


def export_sft(root: Path, batches: dict[str, list[Sample]], prompt: str) -> None:
    out = root / "sft"
    out.mkdir()
    registry = {}
    for split, name in SFT_SPLITS.items():
        write_json(
            out / f"{name}.json", [render_row(row, prompt) for row in batches[split]]
        )
        registry[name] = {
            "file_name": f"{name}.json",
            "formatting": "sharegpt",
            "columns": {"messages": "conversations", "images": "images"},
            "tags": {
                "role_tag": "from",
                "content_tag": "value",
                "user_tag": "human",
                "assistant_tag": "gpt",
            },
        }
    write_json(out / "dataset_info.json", registry)
    check_sft(root, batches, prompt)


def check_sft(root: Path, batches: dict[str, list[Sample]], prompt: str) -> None:
    directory = root / "sft"
    registry = json.loads((directory / "dataset_info.json").read_text())
    if set(registry) != set(SFT_SPLITS.values()) or "<image>" in prompt:
        raise ValueError("SFT registry or image placeholders are invalid")
    if set((directory).iterdir()) != {directory / "dataset_info.json"} | {
        directory / f"{name}.json" for name in SFT_SPLITS.values()
    }:
        raise ValueError("Unexpected file in SFT directory")
    for split, name in SFT_SPLITS.items():
        if registry[name]["file_name"] != f"{name}.json":
            raise ValueError(f"Incorrect registry path for {name}")
        content = json.loads((directory / f"{name}.json").read_text())
        expected = batches[split]
        if len(content) != len(expected):
            raise ValueError(f"Divergent SFT coverage for {split}")
        for item, sample in zip(content, expected, strict=True):
            expected_split = "train" if split == "train25" else split
            if sample.split != expected_split or item != render_row(sample, prompt):
                raise ValueError(
                    f"SFT split/label/image mismatch for {sample.sample_id}"
                )
            if not safe_path(root, sample.image_path).is_file():
                raise ValueError(f"Missing SFT image: {sample.image_path}")
