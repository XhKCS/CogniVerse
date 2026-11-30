"""Shared Qwen3-VL inputs and local base/LoRA inference."""

import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import torch
from PIL import Image

from cogniverse.common.schemas import (
    InferenceOptions,
    ModelHealth,
    ModelID,
    RecognitionResult,
)

IMAGE_TOKEN = "<|image_pad|>"


def local_snapshot(path: Path, revision: str) -> Path:
    path = path.resolve(strict=True)
    if path.name != revision:
        raise ValueError(
            "Point --model-dir to a local snapshot named with the configured revision"
        )
    index = json.loads((path / "model.safetensors.index.json").read_text())
    missing = [
        name
        for name in set(index["weight_map"].values())
        if not (path / name).is_file()
    ]
    if missing:
        raise FileNotFoundError(f"Incomplete local snapshot, missing {sorted(missing)}")
    return path


def encode_inference(processor, image: Image.Image, config: dict):
    from llamafactory.data.mm_plugin import get_mm_plugin

    # Use the same image regularization as the pinned training plug-in.
    plugin = get_mm_plugin(
        name="qwen3_vl", image_token=IMAGE_TOKEN, video_token="<|video_pad|>"
    )
    image = plugin._regularize_images(
        [image],
        image_min_pixels=config["image_min_pixels"],
        image_max_pixels=config["image_max_pixels"],
    )["images"][0]
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image"},
                {"type": "text", "text": config["prompt"]},
            ],
        }
    ]
    text = processor.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    return processor(text=[text], images=[image], return_tensors="pt")


class QwenRecognizer:
    def __init__(
        self,
        model_id: ModelID,
        snapshot: Path,
        adapter: Path | None,
        revision: str,
        device: str,
        config: dict,
    ) -> None:
        self.model_id, self.snapshot, self.adapter = model_id, snapshot, adapter
        self.revision, self.device, self.config = revision, device, config
        self.model = self.processor = self.generation = None

    def load(self) -> None:
        from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

        if not self.device.startswith("cuda") or not torch.cuda.is_bf16_supported(
            including_emulation=False
        ):
            raise RuntimeError(
                "The pinned Qwen3-VL profile requires CUDA and native BF16"
            )
        self.processor = AutoProcessor.from_pretrained(
            self.snapshot, local_files_only=True
        )
        model = Qwen3VLForConditionalGeneration.from_pretrained(
            self.snapshot,
            dtype=torch.bfloat16,
            attn_implementation=self.config["attention"],
            local_files_only=True,
            device_map={"": self.device},
        )
        if self.adapter is not None:
            from peft import PeftModel

            model = PeftModel.from_pretrained(
                model, self.adapter, is_trainable=False, local_files_only=True
            )
        self.model = model.eval()
        self.generation = deepcopy(model.generation_config)
        self.generation.do_sample = False
        self.generation.temperature = None
        self.generation.top_p = None
        self.generation.top_k = None
        self.generation.max_new_tokens = self.config["max_new_tokens"]
        torch.cuda.synchronize(self.device)

    def recognize(
        self, image: Image.Image, *, options: InferenceOptions
    ) -> RecognitionResult:
        if self.model is None or options.model_id != self.model_id:
            raise RuntimeError("Qwen adapter is unavailable or mismatched")
        torch.cuda.reset_peak_memory_stats(self.device)
        try:
            inputs = encode_inference(
                self.processor, image.convert("RGB"), self.config
            ).to(self.device)
            with torch.inference_mode():
                full = self.model.generate(
                    **inputs,
                    generation_config=self.generation,
                    use_model_defaults=False,
                )
            generated = full[:, inputs["input_ids"].shape[1] :]
            raw = self.processor.batch_decode(
                generated, skip_special_tokens=True, clean_up_tokenization_spaces=False
            )[0]
            count = generated.shape[1]
            ended = count > 0 and int(generated[0, -1]) in self.generation.eos_token_id
            capped = count >= self.generation.max_new_tokens and not ended
            result = RecognitionResult(
                self.model_id,
                self.revision,
                "invalid" if capped else "ok",
                raw,
                error_code="TRUNCATED" if capped else None,
                finish_reason="length" if capped else "stop",
                generated_tokens=count,
            )
        finally:
            torch.cuda.synchronize(self.device)
        return replace(
            result,
            peak_vram_mb=torch.cuda.max_memory_allocated(self.device) / 2**20,
            peak_reserved_mb=torch.cuda.max_memory_reserved(self.device) / 2**20,
        )

    def health(self) -> ModelHealth:
        return ModelHealth(
            self.model_id,
            self.revision,
            "ready" if self.model is not None else "unavailable",
            self.device,
        )

    def unload(self) -> None:
        self.model = self.processor = self.generation = None
