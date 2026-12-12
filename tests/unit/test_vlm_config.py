"""The shared VLM profile must not drift from the executable zero-shot profile."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SHARED = yaml.safe_load((ROOT / "configs" / "vlm_shared.yaml").read_text())
ZERO = yaml.safe_load((ROOT / "configs" / "vlm_zero.yaml").read_text())
LORA = yaml.safe_load((ROOT / "configs" / "vlm_lora.yaml").read_text())


def test_zero_shot_profile_keeps_shared_contract():
    for key, value in SHARED.items():
        if key == "schema":
            continue
        assert ZERO.get(key) == value, key


def test_prompt_is_the_registered_transcription_instruction():
    prompt = ZERO["prompt"]
    assert prompt.startswith(
        "You are an expert in handwritten mathematical formula recognition"
    )
    assert "Transcribe the handwritten mathematical expression" in prompt
    assert "Do not solve, simplify, correct, or add content." in prompt
    assert "Return only the LaTeX expression" in prompt
    assert "few-shot" not in prompt.lower()
    assert ZERO["prompt_version"] == "vlm-zero-prompt-v2-p6"
    assert ZERO["do_sample"] is False
    assert ZERO["max_new_tokens"] == 256
    assert ZERO["model_revision"] == "ebb281ec70b05090aa6165b016eac8ec08e71b17"


def test_zero_shot_and_lora_use_the_same_prompt():
    assert ZERO["prompt"] == LORA["prompt"]


def test_lora_profile_reuses_the_pinned_base_and_decoding():
    assert LORA["model_id"] == ZERO["model_id"]
    assert LORA["model_revision"] == ZERO["model_revision"]
    assert LORA["dtype"] == "bfloat16"
    assert LORA["do_sample"] is False
    assert LORA["max_new_tokens"] == 256
    assert LORA["image_min_pixels"] == ZERO["image_min_pixels"]
    assert LORA["image_max_pixels"] == ZERO["image_max_pixels"]
    assert LORA["lora_rank"] == 16
    assert LORA["lora_alpha"] == 32


def test_lora_prompt_is_the_cv_bundle_p6_instruction():
    prompt = LORA["prompt"]
    assert prompt.startswith("You are an expert in handwritten mathematical formula recognition")
    assert "Transcribe the handwritten mathematical expression" in prompt
    assert "Do not solve, simplify, correct, or add content." in prompt
    assert "Return only the LaTeX expression" in prompt
    assert LORA["adapter_sha256"] == (
        "cff9e863f8f386f540938781e06d60e0153db2b2a464eceae4d14ccfedf441e4"
    )
    assert LORA["adapter_training_prompt_sha256"] == (
        "458a172c966d763f0a73dc763e05789d85374788b22a283b49f91fe6c31d5754"
    )
