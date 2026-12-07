"""Inference with the pinned BTTR network and a local Lightning checkpoint."""

from dataclasses import replace
from pathlib import Path

import torch
from PIL import Image
from torchvision.transforms import ToTensor

from cogniverse.common.schemas import InferenceOptions, ModelHealth, RecognitionResult
from cogniverse.models.bttr_preprocess import partner_normalize, to_bttr_input


class BTTRRecognizer:
    def __init__(
        self,
        checkpoint: Path,
        revision: str,
        device: str,
        config: dict,
        *,
        model_id: str = "bttr",
    ) -> None:
        self.checkpoint, self.revision, self.device, self.config = (
            checkpoint,
            revision,
            device,
            config,
        )
        self.model_id = model_id
        self.model = None

    def load(self) -> None:
        from bttr.lit_bttr import LitBTTR

        self.model = (
            LitBTTR.load_from_checkpoint(
                self.checkpoint, map_location="cpu", weights_only=True
            )
            .to(self.device)
            .eval()
        )

    def recognize(
        self, image: Image.Image, *, options: InferenceOptions
    ) -> RecognitionResult:
        from bttr.datamodule.datamodule import vocab

        if self.model is None or options.model_id != self.model_id:
            raise RuntimeError("BTTR adapter is unavailable or mismatched")
        cuda = self.device.startswith("cuda")
        if cuda:
            torch.cuda.reset_peak_memory_stats(self.device)
        try:
            if self.config.get("preprocess") == "partner":
                processed = partner_normalize(image)
            else:
                processed = to_bttr_input(
                    image,
                    self.config.get("binarize", False),
                    max_width=self.config.get("max_width"),
                )
            pixels = ToTensor()(processed).unsqueeze(0).to(self.device)
            mask = torch.zeros(
                pixels.shape[:1] + pixels.shape[2:],
                dtype=torch.bool,
                device=self.device,
            )
            with torch.inference_mode():
                candidates = self.model.bttr.beam_search(
                    pixels, mask, self.config["beam_size"], self.config["max_len"]
                )
                best = max(
                    candidates,
                    key=lambda h: float(h.score) / len(h) ** self.config["alpha"],
                )
                raw = vocab.indices2label(best.seq)
            capped = len(best.seq) >= self.config["max_len"]
            result = RecognitionResult(
                self.model_id,
                self.revision,
                "invalid" if capped else "ok",
                raw,
                error_code="TRUNCATED" if capped else None,
                finish_reason="length" if capped else "stop",
                generated_tokens=len(best.seq),
            )
        finally:
            if cuda:
                torch.cuda.synchronize(self.device)
        if cuda:
            result = replace(
                result,
                peak_vram_mb=torch.cuda.max_memory_allocated(self.device) / 2**20,
                peak_reserved_mb=torch.cuda.max_memory_reserved(self.device) / 2**20,
            )
        return result

    def health(self) -> ModelHealth:
        return ModelHealth(
            self.model_id,
            self.revision,
            "ready" if self.model is not None else "unavailable",
            self.device,
        )

    def unload(self) -> None:
        self.model = None
