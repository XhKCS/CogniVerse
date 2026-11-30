"""Construct registered recognizers with explicit local artifacts and configuration."""

import json
import subprocess
from pathlib import Path

import yaml

from cogniverse.common.files import safe_path, sha256_file
from cogniverse.common.schemas import FormulaRecognizer, ModelID

BTTR_COMMIT = "43cabd43a3447ed62900182826325bd8810b9238"


def build_recognizer(
    model_id: ModelID,
    config_path: Path,
    artifact: Path,
    adapter: Path | None,
    device: str,
) -> tuple[FormulaRecognizer, dict]:
    cfg = yaml.safe_load(config_path.read_text())
    info = {
        "configuration_file_sha256": sha256_file(config_path),
        "artifact": str(artifact.resolve()),
    }
    if model_id == "bttr":
        from cogniverse.models.bttr import BTTRRecognizer

        checkout = Path(__file__).resolve().parents[3] / "third_party/BTTR"
        commit = subprocess.check_output(
            ["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True
        ).strip()
        dirty = subprocess.check_output(
            ["git", "-C", str(checkout), "status", "--porcelain"], text=True
        )
        if commit != BTTR_COMMIT or dirty:
            raise ValueError("BTTR checkout differs from the pinned upstream revision")
        if adapter:
            raise ValueError("BTTR accepts a checkpoint only")
        inference = {
            key: cfg["model"][key] for key in ("beam_size", "max_len", "alpha")
        }
        revision = sha256_file(artifact)
        info.update(
            upstream_revision=commit, settings=inference, checkpoint_sha256=revision
        )
        return BTTRRecognizer(artifact, revision, device, inference), info

    from cogniverse.models.qwen import QwenRecognizer, local_snapshot

    if cfg["dtype"] != "bfloat16" or (model_id == "qwen3vl_lora") != (
        adapter is not None
    ):
        raise ValueError(
            "Use the BF16 Qwen profile and provide an adapter only for qwen3vl_lora"
        )
    revision = cfg["model_revision"]
    snapshot = local_snapshot(artifact, revision)
    index = json.loads((snapshot / "model.safetensors.index.json").read_text())
    artifacts = {
        "config.json",
        "generation_config.json",
        "model.safetensors.index.json",
        "preprocessor_config.json",
        "video_preprocessor_config.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "chat_template.json",
        "merges.txt",
        "vocab.json",
        *index["weight_map"].values(),
    }
    info.update(
        base_revision=revision,
        base_sha256={
            name: sha256_file(safe_path(snapshot, name)) for name in sorted(artifacts)
        },
        settings=cfg | {"do_sample": False, "use_model_defaults": False},
    )
    if adapter:
        config = adapter / "adapter_config.json"
        weights = adapter / "adapter_model.safetensors"
        adapter_config = json.loads(config.read_text())
        base = adapter_config.get("base_model_name_or_path", "").rstrip("/")
        if base not in (cfg["model_id"],) and Path(base).name != revision:
            raise ValueError("Adapter declares a different base model")
        info.update(
            adapter_path=str(adapter.resolve()),
            adapter_config_sha256=sha256_file(config),
            adapter_sha256=sha256_file(weights),
        )
        revision += "+" + info["adapter_sha256"]
    return QwenRecognizer(model_id, snapshot, adapter, revision, device, cfg), info
