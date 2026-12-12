"""Runtime configuration shared by the API, queue and static frontend."""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "app.yaml"
MODEL_ORDER = ("bttr", "bttr_seed7", "qwen3vl_zero", "qwen3vl_lora")


@dataclass(frozen=True)
class ModelProfile:
    model_id: str
    label: str
    worker_url: str
    config_path: str
    artifact: str
    adapter: str | None = None
    description: str = ""


@dataclass(frozen=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8000
    upload_max_bytes: int = 10 * 1024 * 1024
    image_max_pixels: int = 20_000_000
    queue_max_jobs: int = 4
    model_timeout_s: float = 120.0
    storage_dir: Path = PROJECT_ROOT / "data" / "app"
    db_path: Path = PROJECT_ROOT / "data" / "app" / "cogniverse.sqlite3"
    static_dir: Path = PROJECT_ROOT / "app" / "frontend" / "dist"
    photo_formulas_path: Path = PROJECT_ROOT / "data" / "photo_test" / "formulas.json"
    node: str = "node"
    cors_origins: tuple[str, ...] = ()
    models: dict[str, ModelProfile] = field(default_factory=dict)
    project_root: Path = PROJECT_ROOT

    @property
    def image_dir(self) -> Path:
        return self.storage_dir / "images"

    @property
    def data_root(self) -> Path:
        return self.project_root / "data"

    def public_dict(self) -> dict:
        return {
            "service": "cogniverse",
            "host": self.host,
            "port": self.port,
            "upload_max_bytes": self.upload_max_bytes,
            "image_max_pixels": self.image_max_pixels,
            "queue_max_jobs": self.queue_max_jobs,
            "model_timeout_s": self.model_timeout_s,
            "models": list(self.models),
        }


def _resolve(root: Path, value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else (root / path).resolve()


def _model_profiles(root: Path, raw: dict) -> dict[str, ModelProfile]:
    worker_urls = raw.get("worker_urls", {})
    configured = raw.get("models", {})
    defaults = {
        "bttr": {
            "label": "BTTR（专用基线）",
            "config_path": "configs/bttr_web.yaml",
            "description": "Phase 2 基线；Web 对照片自动二值化并限制宽度",
            "artifact": "checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt",
        },
        "bttr_seed7": {
            "label": "BTTR（同伴 seed7 辅助对照）",
            "config_path": "configs/bttr_seed7.yaml",
            "artifact": "checkpoints/bttr/official-seed7/best.ckpt",
            "description": "同伴独立重训的 BTTR（官方代码，seed7/60 epoch）；用于真实照片效果对照",
        },
        "qwen3vl_zero": {
            "label": "Qwen3-VL-4B-Instruct 零样本",
            "config_path": "configs/vlm_zero.yaml",
            "artifact": ".cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17",
        },
        "qwen3vl_lora": {
            "label": "Qwen3-VL-4B LoRA 微调",
            "config_path": "configs/vlm_lora.yaml",
            "artifact": ".cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17",
            "adapter": "checkpoints/qwen3vl_lora/phase4-cv-bundle",
            "description": "同伴 Phase 4 LoRA（epoch3，P6）；作为 M3 使用；官方 test 可用，val884 不可比，见 docs/progress/phase4.md",
        },
    }
    default_urls = {
        "bttr": "http://127.0.0.1:8011",
        "bttr_seed7": "http://127.0.0.1:8014",
        "qwen3vl_zero": "http://127.0.0.1:8012",
        "qwen3vl_lora": "http://127.0.0.1:8013",
    }
    worker_keys = {
        "bttr": "bttr",
        "bttr_seed7": "bttr_seed7",
        "qwen3vl_zero": "vlm",
        "qwen3vl_lora": "lora",
    }
    profiles = {}
    for model_id in MODEL_ORDER:
        entry = defaults[model_id] | configured.get(model_id, {})
        profiles[model_id] = ModelProfile(
            model_id=model_id,
            label=entry["label"],
            worker_url=worker_urls.get(worker_keys[model_id], default_urls[model_id]),
            config_path=entry["config_path"],
            artifact=entry["artifact"],
            adapter=entry.get("adapter"),
            description=entry.get("description", ""),
        )
    return profiles


def load_settings(
    path: Path | str | None = None, environ: dict[str, str] | None = None
) -> Settings:
    environ = dict(os.environ if environ is None else environ)
    config_path = Path(environ.get("APP_CONFIG", path or DEFAULT_CONFIG))
    if not config_path.is_absolute():
        config_path = PROJECT_ROOT / config_path
    raw = yaml.safe_load(config_path.read_text()) or {}
    root = _resolve(PROJECT_ROOT, environ.get("APP_PROJECT_ROOT", raw.get("project_root", ".")))

    storage = environ.get("APP_STORAGE_DIR", raw.get("storage_dir", "data/app"))
    db_path = environ.get("APP_DB_PATH", raw.get("db_path", "data/app/cogniverse.sqlite3"))
    static = environ.get("APP_STATIC_DIR", raw.get("static_dir", "app/frontend/dist"))
    photo_formulas = environ.get(
        "APP_PHOTO_FORMULAS", raw.get("photo_formulas", "data/photo_test/formulas.json")
    )
    models = _model_profiles(root, raw)
    if "BTTR_WORKER_URL" in environ:
        models["bttr"] = replace(models["bttr"], worker_url=environ["BTTR_WORKER_URL"])
    if "BTTR_SEED7_WORKER_URL" in environ:
        models["bttr_seed7"] = replace(
            models["bttr_seed7"], worker_url=environ["BTTR_SEED7_WORKER_URL"]
        )
    if "VLM_WORKER_URL" in environ:
        models["qwen3vl_zero"] = replace(
            models["qwen3vl_zero"], worker_url=environ["VLM_WORKER_URL"]
        )
    if "VLM_LORA_WORKER_URL" in environ:
        models["qwen3vl_lora"] = replace(
            models["qwen3vl_lora"], worker_url=environ["VLM_LORA_WORKER_URL"]
        )

    host = environ.get("APP_HOST", raw.get("host", "127.0.0.1"))
    port = int(environ.get("APP_PORT", raw.get("port", 8000)))
    origins = raw.get("cors_origins") or [
        f"http://127.0.0.1:{port}",
        f"http://localhost:{port}",
    ]
    return Settings(
        host=host,
        port=port,
        upload_max_bytes=int(raw.get("upload_max_bytes", 10 * 1024 * 1024)),
        image_max_pixels=int(raw.get("image_max_pixels", 20_000_000)),
        queue_max_jobs=int(raw.get("queue_max_jobs", 4)),
        model_timeout_s=float(raw.get("model_timeout_s", 120)),
        storage_dir=_resolve(root, storage),
        db_path=_resolve(root, db_path),
        static_dir=_resolve(root, static),
        photo_formulas_path=_resolve(root, photo_formulas),
        node=environ.get("CV_NODE", raw.get("node", "node")),
        cors_origins=tuple(origins),
        models=models,
        project_root=root,
    )
