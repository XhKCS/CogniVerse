"""Unit tests for the frozen E5 degradation functions."""

from __future__ import annotations

import numpy as np
from PIL import Image

from cogniverse.data.degrade import CONDITIONS, degrade


def _formula() -> Image.Image:
    image = Image.new("L", (120, 60), 255)
    for x in range(20, 100):
        image.putpixel((x, 30), 0)
    return image


def test_clean_is_a_pixel_copy() -> None:
    source = _formula()
    result = degrade(source, "clean", sample_id="a", seed=42)
    assert np.array_equal(np.asarray(result.image), np.asarray(source))
    assert result.params == {"type": "clean"}


def test_conditions_are_deterministic_and_sample_dependent() -> None:
    source = _formula()
    first = degrade(source, "rotate_heavy", sample_id="a", seed=42).image
    second = degrade(source, "rotate_heavy", sample_id="a", seed=42).image
    other = degrade(source, "rotate_heavy", sample_id="b", seed=42).image
    assert np.array_equal(np.asarray(first), np.asarray(second))
    assert not np.array_equal(np.asarray(first), np.asarray(other))


def test_blur_preserves_size_and_softens_edges() -> None:
    source = _formula()
    result = degrade(source, "blur_heavy", sample_id="a", seed=42)
    assert result.image.size == source.size
    assert result.params["sigma"] >= 1.0
    assert np.asarray(result.image).std() < np.asarray(source).std()


def test_rotation_expands_with_white_corners() -> None:
    source = _formula()
    result = degrade(source, "rotate_heavy", sample_id="a", seed=42)
    assert result.image.width >= source.width
    assert result.image.height >= source.height
    assert np.asarray(result.image).max() == 255
    assert -12 <= result.params["angle_deg"] <= 12


def test_illumination_darkens_but_keeps_dynamic_range() -> None:
    source = _formula()
    result = degrade(source, "illumination_heavy", sample_id="a", seed=42)
    array = np.asarray(result.image)
    assert array.min() >= 0 and array.max() <= 255
    assert float(np.median(array)) < 255
    assert result.params["shadow"] == CONDITIONS["illumination_heavy"]["shadow"]
