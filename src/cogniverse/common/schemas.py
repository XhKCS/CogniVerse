"""Data and inference contracts shared by all model environments."""

from dataclasses import dataclass
from typing import Literal, Protocol

from PIL import Image

ModelID = Literal["bttr", "bttr_seed7", "qwen3vl_zero", "qwen3vl_lora"]
Status = Literal["ok", "invalid", "timeout", "error"]
MODEL_IDS = ("bttr", "bttr_seed7", "qwen3vl_zero", "qwen3vl_lora")
OFFICIAL_TESTS = ("test2014", "test2016", "test2019")
SPLITS = ("train", "val", *OFFICIAL_TESTS, "photo_dev", "photo_test")


@dataclass(frozen=True)
class Sample:
    sample_id: str
    source: str
    source_id: str
    split: str
    image_path: str
    latex_raw: str
    latex_target: str
    width: int
    height: int
    sha256: str
    pixel_sha256: str
    phash: str
    group_id: str | None
    writer_id: str | None
    tags: list[str]
    token_count: int


@dataclass(frozen=True)
class InferenceOptions:
    model_id: ModelID
    profile: Literal["smoke", "frozen_eval", "app"]
    timeout_s: float


@dataclass(frozen=True)
class RecognitionResult:
    model_id: ModelID
    model_revision: str
    status: Status
    raw_output: str
    latex_pred: str = ""
    latency_ms: float | None = None
    error_code: str | None = None
    error_message: str | None = None
    finish_reason: str | None = None
    renderable: bool | None = None
    generated_tokens: int | None = None
    peak_vram_mb: float | None = None
    peak_reserved_mb: float | None = None


@dataclass(frozen=True)
class ModelHealth:
    model_id: ModelID
    model_revision: str
    status: Literal["ready", "unavailable"]
    device: str
    reason: str | None = None


@dataclass(frozen=True)
class Prediction:
    run_id: str
    model_id: ModelID
    sample_id: str
    split: str
    status: Status
    raw_output: str
    latex_pred: str
    latency_ms: float | None
    error_code: str | None
    model_revision: str
    error_message: str | None = None
    finish_reason: str | None = None
    renderable: bool | None = None
    generated_tokens: int | None = None
    peak_vram_mb: float | None = None
    peak_reserved_mb: float | None = None


class FormulaRecognizer(Protocol):
    def load(self) -> None: ...
    def recognize(
        self, image: Image.Image, *, options: InferenceOptions
    ) -> RecognitionResult: ...
    def health(self) -> ModelHealth: ...
    def unload(self) -> None: ...
