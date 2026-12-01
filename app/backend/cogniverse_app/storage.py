"""Validated image storage for user uploads."""

from __future__ import annotations

import io
import uuid
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}


class ImageRejected(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class StoredImage:
    image_id: str
    storage_key: str
    sha256: str
    mime: str
    width: int
    height: int


def decode_upload(data: bytes, *, max_bytes: int, max_pixels: int) -> Image.Image:
    if not data:
        raise ImageRejected("EMPTY_FILE", "文件为空")
    if len(data) > max_bytes:
        raise ImageRejected("FILE_TOO_LARGE", "文件超过大小上限")
    try:
        with Image.open(io.BytesIO(data)) as probe:
            detected = probe.format
            if detected not in ALLOWED_FORMATS:
                raise ImageRejected("UNSUPPORTED_FORMAT", "仅支持 PNG、JPEG、WebP")
            if probe.width < 1 or probe.height < 1:
                raise ImageRejected("INVALID_IMAGE", "图片尺寸无效")
            if probe.width * probe.height > max_pixels:
                raise ImageRejected("IMAGE_TOO_LARGE", "图片像素超过上限")
            probe.load()
            image = ImageOps.exif_transpose(probe).convert("RGB")
    except ImageRejected:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ImageRejected("INVALID_IMAGE", "无法解码为有效图片") from exc
    if image.width * image.height > max_pixels:
        raise ImageRejected("IMAGE_TOO_LARGE", "图片像素超过上限")
    return image


def store_image(image: Image.Image, image_dir: Path) -> StoredImage:
    image_dir.mkdir(parents=True, exist_ok=True)
    image_id = str(uuid.uuid4())
    storage_key = f"{image_id}.png"
    target = image_dir / storage_key
    if target.parent.resolve() != image_dir.resolve():
        raise ImageRejected("INVALID_IMAGE", "存储路径无效")
    image.save(target, format="PNG", optimize=False)
    data = target.read_bytes()
    return StoredImage(
        image_id=image_id,
        storage_key=storage_key,
        sha256=sha256(data).hexdigest(),
        mime="image/png",
        width=image.width,
        height=image.height,
    )


def safe_image_path(image_dir: Path, storage_key: str) -> Path:
    candidate = (image_dir / storage_key).resolve()
    if candidate.parent != image_dir.resolve() or not candidate.is_file():
        raise FileNotFoundError(storage_key)
    return candidate
