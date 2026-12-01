"""The shared VLM profile must not drift from the executable zero-shot profile."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SHARED = yaml.safe_load((ROOT / "configs" / "vlm_shared.yaml").read_text())
ZERO = yaml.safe_load((ROOT / "configs" / "vlm_zero.yaml").read_text())


def test_zero_shot_profile_keeps_shared_contract():
    for key, value in SHARED.items():
        if key == "schema":
            continue
        assert ZERO.get(key) == value, key


def test_prompt_is_the_registered_transcription_instruction():
    prompt = ZERO["prompt"]
    assert "Transcribe the handwritten mathematical expression" in prompt
    assert "Do not solve, simplify, correct, or add content." in prompt
    assert "Return only the LaTeX expression" in prompt
    assert "few-shot" not in prompt.lower()
    assert ZERO["do_sample"] is False
    assert ZERO["max_new_tokens"] == 256
    assert ZERO["model_revision"] == "ebb281ec70b05090aa6165b016eac8ec08e71b17"
