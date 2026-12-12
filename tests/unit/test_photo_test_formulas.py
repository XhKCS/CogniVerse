"""The curated photo_test catalogue stays valid and reproducible."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from cogniverse.common.latex import analyze_latex

ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = ROOT / "data" / "photo_test" / "formulas.json"


def test_photo_test_catalogue_has_120_valid_unique_formulas():
    payload = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    rows = payload["formulas"]
    assert len(rows) == 120
    assert len({row["latex"] for row in rows}) == 120
    assert Counter(row["category"] for row in rows) == {
        "分数与分式": 20,
        "根式与幂": 20,
        "方程与多项式": 20,
        "三角与对数": 20,
        "微积分与求和": 20,
        "矩阵与多行结构": 20,
    }
    for row in rows:
        assert analyze_latex(row["latex"]).error is None, row
