"""Image preprocessing for the BTTR inference adapter.

BTTR was trained on CROHME BMPs and consumes bright strokes on a black
background. Canonical project PNGs are white-background/black-ink, so the
adapter normally just inverts them. Phone photos have gray paper, shadows and
compression noise; a global threshold can leave a large gray background. The
``auto`` mode detects such non-binary images, removes low-frequency background
illumination, applies Otsu thresholding, and emits the same bright-on-dark
polarity as the training inputs. Already binary images are left on the exact
legacy path.
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter, ImageOps


def _otsu_threshold(gray: np.ndarray) -> int:
    histogram = np.bincount(gray.ravel(), minlength=256).astype(np.float64)
    total = int(gray.size)
    if total == 0:
        return 127
    sum_total = float((np.arange(256, dtype=np.float64) * histogram).sum())
    sum_background = 0.0
    weight_background = 0.0
    best_threshold = 127
    best_variance = -1.0
    for threshold in range(256):
        weight_background += histogram[threshold]
        if weight_background == 0:
            continue
        weight_foreground = total - weight_background
        if weight_foreground == 0:
            break
        sum_background += threshold * histogram[threshold]
        mean_background = sum_background / weight_background
        mean_foreground = (sum_total - sum_background) / weight_foreground
        variance = (
            weight_background
            * weight_foreground
            * (mean_background - mean_foreground) ** 2
        )
        if variance > best_variance:
            best_variance = variance
            best_threshold = threshold
    return best_threshold


def _midtone_fraction(gray: np.ndarray) -> float:
    """Fraction of pixels that are neither near-black nor near-white."""
    if gray.size == 0:
        return 0.0
    return float(((gray > 16) & (gray < 239)).mean())


def _binarize(gray: np.ndarray) -> Image.Image:
    """Return a bright-stroke-on-black image after illumination normalization."""
    if int(gray.max()) - int(gray.min()) < 8:
        # Blank/near-blank input: keep the legacy path rather than inventing ink.
        return ImageOps.invert(Image.fromarray(gray, mode="L"))

    light_background = float(np.median(gray)) >= 128
    if light_background:
        # Remove low-frequency paper/shadow illumination before Otsu.
        background = np.asarray(
            Image.fromarray(gray, mode="L").filter(ImageFilter.GaussianBlur(radius=10)),
            dtype=np.float32,
        )
        normalized = np.clip(
            gray.astype(np.float32) / np.maximum(background, 1.0) * 200.0,
            0,
            255,
        ).astype(np.uint8)
        threshold = min(245, max(10, _otsu_threshold(normalized)))
        ink = normalized < threshold
    else:
        # Dark board / light chalk: raw Otsu already separates the two modes.
        threshold = min(245, max(10, _otsu_threshold(gray)))
        ink = gray > threshold
    return Image.fromarray(np.where(ink, 255, 0).astype(np.uint8), mode="L")


def partner_normalize(image: Image.Image) -> Image.Image:
    """Reproduce the teammate bundle's ``bttr_image_norm.normalize_image``.

    Used only by the teammate-seed7 Web model so its advertised preprocessing
    (edge-polarity, single-line height 100, global Otsu) is preserved.
    """
    array = np.asarray(image.convert("L"))
    edge = np.concatenate([array[0], array[-1], array[:, 0], array[:, -1]])
    if float(np.median(edge)) >= 128:
        image = ImageOps.invert(image)
    if image.height > 120 and image.width / image.height >= 3:
        width = max(8, min(1280, round(image.width * 100 / image.height)))
        image = image.resize((width, 100), Image.BILINEAR)
    array = np.asarray(image.convert("L"))
    threshold = _otsu_threshold(array)
    return Image.fromarray(
        np.where(array > threshold, 255, 0).astype(np.uint8), mode="L"
    )


def to_bttr_input(
    image: Image.Image,
    mode: bool | str = "auto",
    *,
    max_width: int | None = None,
) -> Image.Image:
    """Convert an uploaded/canonical image to the BTTR input polarity.

    ``mode``:
    - ``False`` / ``"none"``: legacy grayscale inversion, no thresholding.
    - ``True`` / ``"auto"``: threshold only non-binary (photo-like) images.
    - ``"always"``: threshold every image (diagnostics only).

    ``max_width`` applies only after the photo path has been taken; canonical
    binary CROHME images stay at their original size so frozen evaluation is
    reproducible.
    """
    gray = np.asarray(image.convert("L"), dtype=np.uint8)
    if mode in (False, None, "none"):
        return ImageOps.invert(image.convert("L"))
    if mode != "always" and _midtone_fraction(gray) < 0.05:
        # CROHME canonical PNGs are already binary; preserve the exact path used
        # by the frozen Phase 2 evaluation.
        return ImageOps.invert(image.convert("L"))
    result = _binarize(gray)
    if max_width and result.width > max_width:
        height = max(1, round(result.height * max_width / result.width))
        result = result.resize((max_width, height), Image.Resampling.LANCZOS)
    return result
