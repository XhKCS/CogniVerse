import os
from dataclasses import asdict, replace

import pytest

from cogniverse.common.latex import analyze_latex, tokenize_latex
from cogniverse.common.schemas import Prediction
from cogniverse.evaluation.metrics import (
    levenshtein,
    render_batch,
    render_inputs,
    score_samples,
    validate_predictions,
)

PLAN = {"run_id": "fixture", "model_id": "bttr", "model_revision": "fixture-only"}


def pred(row, text, status="ok", code=None):
    return Prediction(
        "fixture",
        "bttr",
        row.sample_id,
        row.split,
        status,
        text,
        analyze_latex(text).latex,
        12,
        code,
        "fixture-only",
    )


@pytest.mark.parametrize("change", ["y+1", "x++1", "x+"])
def test_single_symbol_changes_have_one_edit(change):
    assert levenshtein(tokenize_latex(change), tokenize_latex("x+1")) == 1


def test_hand_calculated_denominators(make_sample):
    samples = [make_sample(f"s{x}", "x+1") for x in range(4)]
    rows = [
        pred(samples[0], "x+1"),
        pred(samples[1], "$$x + 1$$"),
        pred(samples[2], "y+1"),
        pred(samples[3], "", "invalid", "EMPTY_OUTPUT"),
    ]
    predictions = validate_predictions(map(asdict, rows), samples, PLAN)
    rendered = {row.sample_id: {"ok": True, "code": None} for row in samples[:3]}
    result, details = score_samples(samples, predictions, rendered)
    assert result["norm_em"] == 1 / 2
    assert result["raw_em"] == 1 / 4
    assert result["ser"] == 4 / 12
    assert result["ned"] == pytest.approx((1 + 1 / 3) / 4)
    assert result["render_rate"] == 3 / 4
    assert result["failure_rate"] == 1 / 4
    assert result["strict_output_rate"] == 2 / 4
    assert details[-1]["error_code"] == "EMPTY_OUTPUT"


def test_missing_duplicate_unknown_and_wrong_split(make_sample):
    a, b = make_sample("a"), make_sample("b")
    first = pred(a, a.latex_raw)
    with pytest.raises(ValueError, match="duplicate"):
        validate_predictions([asdict(first)] * 2, [a, b], PLAN)
    with pytest.raises(ValueError, match="Unknown"):
        validate_predictions(
            [asdict(replace(first, sample_id="different"))], [a, b], PLAN
        )
    with pytest.raises(ValueError, match="Invalid"):
        validate_predictions([asdict(replace(first, split="test2014"))], [a, b], PLAN)
    with pytest.raises(ValueError, match="Missing"):
        score_samples([a, b], {"a": first}, {})
    stats, rows = score_samples([a, b], {"a": first}, {}, fill_missing=True)
    assert (
        stats["failure_rate"] == 1 / 2
        and rows[-1]["error_code"] == "MISSING_PREDICTION"
    )


def test_katex_syntax_unsupported_and_truncation(make_sample):
    rows = [make_sample(f"m{i}") for i in range(3)]
    predictions = {
        row.sample_id: pred(row, raw, status, code)
        for row, (raw, status, code) in zip(
            rows,
            (
                ("x__1", "ok", None),
                (r"\unknown{x}", "ok", None),
                ("x+1", "invalid", "TRUNCATED"),
            ),
            strict=True,
        )
    }
    render, versions = render_batch(
        os.environ.get("CV_NODE", "node"), render_inputs(predictions)
    )
    report, details = score_samples(rows, predictions, render)
    assert versions["options"]["trust"] is False
    assert [row["error_code"] for row in details] == [
        "RENDER_SYNTAX",
        None,
        "TRUNCATED",
    ]
    assert report["render_errors"]["UNSUPPORTED_MACRO"] == 1
    assert report["failure_rate"] == pytest.approx(2 / 3)
    assert report["norm_em"] == 0
    assert report["render_rate"] == pytest.approx(1 / 3)
