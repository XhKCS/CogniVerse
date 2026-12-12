"""Validate the 490-item photo_test prompt list before sending it to members."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from cogniverse.common.latex import analyze_latex

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "data" / "photo_test" / "formulas_490.json"


def test_photo_test_490_is_complete_and_valid():
    payload = json.loads(PATH.read_text(encoding="utf-8"))
    rows = payload["formulas"]
    assert payload["source"]["split"] == "crohme_officialtrain"
    assert payload["source"]["official_test_used"] is False
    assert [row["number"] for row in rows] == list(range(1, 491))
    assert len({row["latex"] for row in rows}) == 490
    assert len({row["shape"] for row in rows}) == 490
    assert Counter(row["member"] for row in rows) == {member: 70 for member in range(1, 8)}
    assert Counter(row["category"] for row in rows) == {
        "分式与分式运算": 70,
        "根式与幂": 70,
        "上下标与求和/积分": 70,
        "上标与指数": 70,
        "下标与基础方程": 70,
        "复杂嵌套": 70,
        "基础表达式与不等式": 70,
    }
    blocked = {item["latex"] for item in payload["quality_blocklist"]}
    assert len(blocked) == 5
    assert not blocked & {row["latex"] for row in rows}
    for row in rows:
        analysis = analyze_latex(row["latex"])
        assert analysis.error is None, row
        assert "\\\\" not in row["latex"]
        assert "\\begin" not in row["latex"]
        assert row["filename"] == f"{row['number']}.png"
