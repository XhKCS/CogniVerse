"""Frozen synthetic degradations for the E5 robustness experiment.

The transform is deliberately small and deterministic.  Every condition is a
pure function of ``(image, condition, sample_id, seed)`` so the same source
image always yields the same degraded pixels, independent of processing order.
All source images in E5 are canonical white-paper/black-ink CROHME PNGs.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from PIL import Image, ImageFilter

CONDITIONS: dict[str, dict[str, Any]] = {
    "clean": {"type": "clean"},
    "blur_light": {"type": "blur", "base_sigma": 0.7},
    "blur_heavy": {"type": "blur", "base_sigma": 1.5},
    "rotate_light": {"type": "rotate", "max_degrees": 5.0},
    "rotate_heavy": {"type": "rotate", "max_degrees": 12.0},
    "illumination_light": {"type": "illumination", "gamma": 0.85, "shadow": 0.12},
    "illumination_heavy": {"type": "illumination", "gamma": 0.65, "shadow": 0.30},
}

CONDITION_ORDER = tuple(CONDITIONS)


@dataclass(frozen=True)
class Degraded:
    image: Image.Image
    params: dict[str, Any]


def _rng(seed: int, sample_id: str, condition: str) -> np.random.Generator:
    key = f"{seed}:{sample_id}:{condition}".encode()
    value = int.from_bytes(hashlib.sha256(key).digest()[:8], "big")
    return np.random.default_rng(value)


def _blur_scale(width: int, height: int) -> float:
    """Scale sigma with the short side, clamped to a human-legible range."""
    return min(1.5, max(0.75, min(width, height) / 100.0))


def degrade(
    image: Image.Image,
    condition: str,
    *,
    sample_id: str,
    seed: int = 42,
) -> Degraded:
    """Apply one frozen E5 condition; never mutates the source image."""
    if condition not in CONDITIONS:
        raise ValueError(f"Unknown E5 condition: {condition}")
    spec = CONDITIONS[condition]
    kind = spec["type"]
    gray = image.convert("L")
    if kind == "clean":
        return Degraded(gray.copy(), {"type": "clean"})

    rng = _rng(seed, sample_id, condition)
    if kind == "blur":
        scale = _blur_scale(gray.width, gray.height)
        sigma = float(spec["base_sigma"]) * scale
        return Degraded(
            gray.filter(ImageFilter.GaussianBlur(radius=sigma)),
            {"type": "blur", "base_sigma": spec["base_sigma"], "scale": scale, "sigma": sigma},
        )

    if kind == "rotate":
        limit = float(spec["max_degrees"])
        angle = float(rng.uniform(-limit, limit))
        # ``expand`` keeps every stroke inside the canvas; white fill matches
        # the source paper and avoids inventing a black border.
        rotated = gray.rotate(
            angle,
            resample=Image.Resampling.BICUBIC,
            expand=True,
            fillcolor=255,
        )
        return Degraded(
            rotated,
            {"type": "rotate", "max_degrees": limit, "angle_deg": angle},
        )

    if kind == "illumination":
        gamma = float(spec["gamma"])
        depth = float(spec["shadow"])
        angle = float(rng.uniform(0, 2 * math.pi))
        array = np.asarray(gray, dtype=np.float32)
        array = 255.0 * np.power(array / 255.0, gamma)
        yy, xx = np.mgrid[0 : gray.height, 0 : gray.width]
        # Centre coordinates, then project onto a random direction.
        x = (xx - (gray.width - 1) / 2) / max(1, gray.width / 2)
        y = (yy - (gray.height - 1) / 2) / max(1, gray.height / 2)
        projection = x * math.cos(angle) + y * math.sin(angle)
        low, high = float(projection.min()), float(projection.max())
        normalized = (projection - low) / max(1e-6, high - low)
        shadow = depth * np.power(normalized, 1.4)
        array = np.clip(array * (1.0 - shadow), 0, 255).astype(np.uint8)
        return Degraded(
            Image.fromarray(array, mode="L"),
            {
                "type": "illumination",
                "gamma": gamma,
                "shadow": depth,
                "shadow_angle_deg": math.degrees(angle),
            },
        )

    raise ValueError(f"Unhandled E5 condition type: {kind}")
