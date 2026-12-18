#!/usr/bin/env python3
"""Score E4-25 validation predictions with the project's Layer-A normalizer.

Usage:
    python tools/score_e4_val.py --gold e4_25_val.jsonl --pred val_epoch1.jsonl --out metrics_epoch1.json

This helper is for checkpoint monitoring/selection. It applies the same lexical
Layer-A `latex-v2-strict` normalization as the project's scorer. The project's
official scorer additionally checks KaTeX render status; final reported numbers
are rescored on the project side.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layer_a_latex import analyze_latex, canonicalize_tokens  # noqa: E402


def levenshtein(a, b):
    if len(b) > len(a):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", required=True, type=Path)
    ap.add_argument("--pred", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    gold = {r["id"]: r["gt"] for r in (json.loads(l) for l in args.gold.open(encoding="utf-8") if l.strip())}
    preds = {r["id"]: r for r in (json.loads(l) for l in args.pred.open(encoding="utf-8") if l.strip())}
    missing = sorted(set(gold) - set(preds))
    extra = sorted(set(preds) - set(gold))
    if missing or extra:
        raise SystemExit(f"sample-id mismatch: missing={len(missing)} extra={len(extra)}")
    correct = 0
    edits = 0
    gold_tokens = 0
    neds = []
    for sid, gt in gold.items():
        raw = preds[sid].get("raw_pred", "")
        analyzed = analyze_latex(raw)
        g_tokens = canonicalize_tokens(analyze_latex(gt).tokens)
        p_tokens = canonicalize_tokens(analyzed.tokens)
        ok = analyzed.error is None and p_tokens == g_tokens
        correct += int(ok)
        d = levenshtein(p_tokens, g_tokens)
        edits += d
        gold_tokens += len(g_tokens)
        neds.append(d / max(1, len(p_tokens), len(g_tokens)))
    n = len(gold)
    metrics = {
        "samples": n,
        "norm_em": correct / n,
        "ser": edits / max(1, gold_tokens),
        "ned": sum(neds) / n,
        "normalizer": "latex-v2-strict",
        "note": "helper metric; project official scorer also evaluates KaTeX render status",
    }
    text = json.dumps(metrics, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
