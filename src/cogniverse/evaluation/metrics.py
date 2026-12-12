"""Corpus metrics joined to gold labels after inference."""

import json
import math
import subprocess
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from statistics import mean

from cogniverse.common.files import json_line
from cogniverse.common.latex import SCORING_NORMALIZER_VERSION, analyze_latex, canonicalize_tokens
from cogniverse.common.schemas import Prediction, Sample

KATEX_CLI = Path(__file__).resolve().parents[3] / "scripts/render/check.mjs"
STATUSES = {"ok", "invalid", "timeout", "error"}


def levenshtein(first: tuple[str, ...], second: tuple[str, ...]) -> int:
    if len(second) > len(first):
        first, second = second, first
    previous = list(range(len(second) + 1))
    for index, left in enumerate(first, 1):
        current = [index]
        for k, right in enumerate(second, 1):
            current.append(
                min(previous[k] + 1, current[-1] + 1, previous[k - 1] + (left != right))
            )
        previous = current
    return previous[-1]


def validate_predictions(
    rows: Iterable[dict], samples: list[Sample], plan: dict
) -> dict[str, Prediction]:
    expected = {row.sample_id: row for row in samples}
    results = {}
    for record in rows:
        pred = Prediction(**record)
        if pred.sample_id not in expected or pred.sample_id in results:
            raise ValueError(f"Unknown or duplicate prediction ID: {pred.sample_id}")
        if (
            pred.run_id != plan["run_id"]
            or pred.model_id != plan["model_id"]
            or pred.model_revision != plan["model_revision"]
            or pred.split != expected[pred.sample_id].split
            or pred.status not in STATUSES
            or not isinstance(pred.raw_output, str)
            or pred.latex_pred != analyze_latex(pred.raw_output).latex
            or (pred.status == "ok") != (pred.error_code is None)
        ):
            raise ValueError(f"Invalid prediction fields for {pred.sample_id}")
        if pred.latency_ms is not None and (
            not math.isfinite(pred.latency_ms) or pred.latency_ms < 0
        ):
            raise ValueError(f"Invalid latency for {pred.sample_id}")
        results[pred.sample_id] = pred
    return results


def render_batch(node: str, latex: dict[str, str]) -> tuple[dict[str, dict], dict]:
    command = [node, str(KATEX_CLI)]
    version = json.loads(
        subprocess.check_output([*command, "--version"], text=True, timeout=20)
    )
    if version["katex"] != "0.19.1" or version["node"] != "v22.22.1":
        raise ValueError(f"Unexpected render toolchain: {version}")
    batch = subprocess.run(
        command,
        input="".join(
            json_line({"sample_id": sid, "latex": value})
            for sid, value in latex.items()
        ),
        text=True,
        capture_output=True,
        check=True,
        timeout=180,
    )
    results = {}
    for line in batch.stdout.splitlines():
        record = json.loads(line)
        sid = record["sample_id"]
        if sid in results or sid not in latex:
            raise ValueError(f"Unexpected render result: {sid}")
        results[sid] = record
    if results.keys() != latex.keys():
        raise ValueError("Renderer output coverage differs from request")
    return results, version


def score_samples(
    samples: list[Sample],
    predictions: dict[str, Prediction],
    render: dict[str, dict],
    *,
    fill_missing: bool = False,
) -> tuple[dict, list[dict]]:
    n = len(samples)
    if not n:
        raise ValueError("Cannot score an empty split")
    if len(predictions) != n and not fill_missing:
        raise ValueError(f"Missing predictions: {n - len(predictions)}")
    records, latencies = [], []
    errors, render_errors = Counter(), Counter()
    for target in samples:
        sid = target.sample_id
        pred = predictions.get(sid)
        raw = pred.raw_output if pred else ""
        analyzed = analyze_latex(raw)
        gold = canonicalize_tokens(analyze_latex(target.latex_target).tokens)
        result = render.get(sid)
        is_renderable = bool(result and result["ok"])
        render_error = result["code"] if result and not result["ok"] else None
        status = pred.status if pred else "error"
        error = pred.error_code if pred else "MISSING_PREDICTION"
        if status == "ok":
            if analyzed.error:
                status, error = "invalid", analyzed.error
            elif render_error in {"RENDER_SYNTAX", "UNSAFE_MACRO", "INVALID_INPUT"}:
                status, error = "invalid", render_error
        if error:
            errors[error] += 1
        if render_error:
            render_errors[render_error] += 1
        analyzed_tokens = canonicalize_tokens(analyzed.tokens)
        edit_tokens = analyzed_tokens if status in {"ok", "invalid"} else ()
        ned_tokens = analyzed_tokens if status == "ok" else ()
        if pred and pred.latency_ms is not None:
            latencies.append(pred.latency_ms)
        records.append(
            {
                "sample_id": sid,
                "status": status,
                "error_code": error,
                "renderable": is_renderable,
                "norm_match": status == "ok" and analyzed_tokens == gold,
                "raw_match": status == "ok" and raw == target.latex_raw,
                "strict_output": status == "ok" and analyzed.strict,
                "symbol_edits": levenshtein(edit_tokens, gold),
                "target_tokens": len(gold),
                "normalized_edit": levenshtein(ned_tokens, gold)
                / max(1, len(ned_tokens), len(gold)),
            }
        )
    total_tokens = sum(r["target_tokens"] for r in records)
    timing = sorted(latencies)

    def percentile(fraction: float) -> float | None:
        if not timing:
            return None
        pos = (len(timing) - 1) * fraction
        low, high = math.floor(pos), math.ceil(pos)
        return timing[low] + (timing[high] - timing[low]) * (pos - low)

    return {
        "samples": n,
        "predictions_present": len(predictions),
        "missing_predictions": n - len(predictions),
        "norm_em": mean(r["norm_match"] for r in records),
        "raw_em": mean(r["raw_match"] for r in records),
        "ser": sum(r["symbol_edits"] for r in records) / total_tokens,
        "ned": mean(r["normalized_edit"] for r in records),
        "failure_rate": mean(r["status"] != "ok" for r in records),
        "render_rate": mean(r["renderable"] for r in records),
        "strict_output_rate": mean(r["strict_output"] for r in records),
        "failure_codes": dict(errors),
        "render_errors": dict(render_errors),
        "latency_samples": len(timing),
        "p50_ms": percentile(0.5),
        "p95_ms": percentile(0.95),
        "peak_allocated_mib": max(
            (
                p.peak_vram_mb
                for p in predictions.values()
                if p.peak_vram_mb is not None
            ),
            default=None,
        ),
        "peak_reserved_mib": max(
            (
                p.peak_reserved_mb
                for p in predictions.values()
                if p.peak_reserved_mb is not None
            ),
            default=None,
        ),
        "normalizer": SCORING_NORMALIZER_VERSION,
    }, records


def render_inputs(predictions: dict[str, Prediction]) -> dict[str, str]:
    return {
        sid: pred.latex_pred
        for sid, pred in predictions.items()
        if pred.status in {"ok", "invalid"}
        and pred.latex_pred
        and not analyze_latex(pred.raw_output).error
    }
