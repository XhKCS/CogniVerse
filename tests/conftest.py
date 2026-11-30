from dataclasses import replace
from hashlib import sha256

import pytest
from PIL import Image

from cogniverse.common.files import sha256_file
from cogniverse.common.latex import analyze_latex, structure
from cogniverse.common.schemas import Sample


@pytest.fixture
def make_sample(tmp_path):
    def build(sample_id="sample", raw="x+1", **changes):
        filename = f"{sample_id}.png"
        path = tmp_path / filename
        if not path.exists():
            Image.frombytes("L", (4, 3), sha256(sample_id.encode()).digest()[:12]).save(
                path
            )
        label = analyze_latex(raw)
        row = Sample(
            sample_id,
            "fixture",
            sample_id,
            "train",
            filename,
            raw,
            label.latex,
            4,
            3,
            sha256_file(path),
            (sample_id.encode().hex() + "0" * 64)[:64],
            f"{len(list(tmp_path.glob('*.png'))):016x}",
            sample_id,
            None,
            structure(label.tokens),
            len(label.tokens),
        )
        return replace(row, **changes)

    return build
