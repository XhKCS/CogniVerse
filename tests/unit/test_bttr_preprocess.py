"""BTTR upload preprocessing: preserve binary inputs, binarize photos."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from cogniverse.models.bttr_preprocess import _midtone_fraction, partner_normalize, to_bttr_input


def _clean_binary() -> Image.Image:
    image = Image.new("L", (120, 60), 255)
    draw = ImageDraw.Draw(image)
    draw.line((15, 30, 105, 30), fill=0, width=4)
    draw.text((30, 15), "x+1", fill=0)
    return image


def _photo_like() -> Image.Image:
    height, width = 60, 160
    yy, xx = np.mgrid[0:height, 0:width]
    background = 178 + 20 * (xx / (width - 1)) + 8 * (yy / (height - 1))
    image = background.astype(np.uint8)
    image[20:40, 30:130] = 35
    return Image.fromarray(image, mode="L")


def _dark_board() -> Image.Image:
    height, width = 60, 160
    image = np.full((height, width), 35, dtype=np.uint8)
    image[20:40, 30:130] = 235
    return Image.fromarray(image, mode="L")


def test_binary_input_uses_exact_legacy_path():
    image = _clean_binary()
    expected = ImageOps.invert(image.convert("L"))
    actual = to_bttr_input(image, "auto")
    assert _midtone_fraction(np.asarray(image)) < 0.05
    assert np.array_equal(np.asarray(actual), np.asarray(expected))


def test_photo_like_input_becomes_binary_bright_on_dark():
    image = _photo_like()
    assert _midtone_fraction(np.asarray(image)) > 0.05
    result = np.asarray(to_bttr_input(image, "auto"))
    assert set(np.unique(result)).issubset({0, 255})
    assert result[30, 80] == 255  # ink
    assert result[2, 2] == 0  # paper background
    assert (result == 255).sum() < result.size // 2


def test_dark_board_with_light_ink_keeps_ink_polarity():
    image = _dark_board()
    result = np.asarray(to_bttr_input(image, "auto"))
    assert set(np.unique(result)).issubset({0, 255})
    assert result[30, 80] == 255
    assert result[2, 2] == 0


def test_disabled_mode_keeps_gray_levels():
    image = _photo_like()
    result = np.asarray(to_bttr_input(image, "none"))
    assert result.min() < 255
    assert result.max() > 0
    assert len(np.unique(result)) > 2


def test_web_profile_binarizes_but_offline_profile_does_not():
    import yaml

    root = Path(__file__).resolve().parents[2]
    web = yaml.safe_load((root / "configs" / "bttr_web.yaml").read_text())
    offline = yaml.safe_load((root / "configs" / "bttr.yaml").read_text())
    assert web["model"]["binarize"] == "auto"
    assert offline["model"]["binarize"] is False


def test_photo_only_width_cap_preserves_binary_images():
    photo = _photo_like()
    capped = to_bttr_input(photo, "auto", max_width=100)
    assert capped.width == 100
    clean = _clean_binary()
    unchanged = to_bttr_input(clean, "auto", max_width=30)
    assert unchanged.width == clean.width


def test_web_profile_sets_width_cap_but_offline_does_not():
    import yaml

    root = Path(__file__).resolve().parents[2]
    web = yaml.safe_load((root / "configs" / "bttr_web.yaml").read_text())
    offline = yaml.safe_load((root / "configs" / "bttr.yaml").read_text())
    assert web["model"]["max_width"] == 450
    assert "max_width" not in offline["model"]


def test_partner_normalize_resizes_single_line_and_keeps_polarity():
    image = _photo_like()
    wide = image.resize((900, 150), Image.Resampling.BILINEAR)
    result = partner_normalize(wide)
    assert result.height == 100
    assert result.width == 600
    array = np.asarray(result)
    assert set(np.unique(array)).issubset({0, 255})
    assert array[array == 255].size > 0


def test_seed7_profile_uses_partner_preprocessing():
    import yaml

    root = Path(__file__).resolve().parents[2]
    seed7 = yaml.safe_load((root / "configs" / "bttr_seed7.yaml").read_text())
    assert seed7["model"]["preprocess"] == "partner"
