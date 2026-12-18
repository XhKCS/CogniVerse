#!/usr/bin/env python3
"""Compute the official CROHME SymLG structural ExpRate for frozen E1 runs.

The script does **not** run any model inference.  It reuses the predictions
already stored under ``results/runs/phase5-e1-*`` and applies the cached
official toolchain:

1. ``tex2symlg`` from the CROHME 2019 ``convert2symLG`` package converts the
   gold caption LaTeX and each model's predicted LaTeX into symbol label graphs
   (SymLG).
2. LgEval ``evaluate`` compares the predicted SymLG directory against the gold
   SymLG directory.

This is the same LaTeX -> SymLG -> LgEval protocol documented by the BTTR
authors and by the CROHME 2019 Task 2 converters.  Gold labels are the official
``caption.txt`` LaTeX shipped with the CROHME/BTTR data; the full InkML/LG
archives are not part of the BTTR distribution.  The resulting metric is
therefore reported as the *gold-LaTeX SymLG protocol*, not as an independently
re-derived InkML graph evaluation.

Failure policy
--------------
* An invalid prediction (the frozen run recorded a non-``ok`` status) is
  counted as incorrect and is not converted.
* A valid prediction whose LaTeX cannot be converted to SymLG is counted as
  incorrect.  LgEval itself also counts a missing output file as incorrect.
* Gold conversion failures are reported explicitly.  The official rate uses
  LgEval's denominator (converted gold files only); the report records the
  gold coverage so that the result is not over-claimed.

Usage
-----
    PYTHONPATH=src .cache/phase1/official/.venv/bin/python \
        scripts/evaluate_structural_exp_rate.py --jobs 8
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cogniverse.common.latex import analyze_latex  # noqa: E402
OFFICIAL = ROOT / ".cache" / "phase1" / "official"
LGEVAL = OFFICIAL / "lgeval"
CONVERTER = LGEVAL / "convert2symLG"
VENV_BIN = OFFICIAL / ".venv" / "bin"
PANDOC_REAL = OFFICIAL / "local-packages" / "root" / "usr" / "bin" / "pandoc"
PANDOC_DATA = (
    OFFICIAL / "local-packages" / "root" / "usr" / "share" / "pandoc" / "data"
)
LOCAL_LIB = (
    OFFICIAL / "local-packages" / "root" / "usr" / "lib" / "x86_64-linux-gnu"
)
LOCAL_PERL5 = OFFICIAL / "local-packages" / "root" / "usr" / "share" / "perl5"
LOCAL_PERL_ARCH = (
    OFFICIAL
    / "local-packages"
    / "root"
    / "usr"
    / "lib"
    / "x86_64-linux-gnu"
    / "perl5"
    / "5.34"
)

RUNS = ROOT / "results" / "runs"
MANIFESTS = ROOT / "data" / "manifests"
SUMMARY = ROOT / "results" / "summary"
REPORTS = ROOT / "reports" / "phase5"
WORK = ROOT / ".cache" / "phase5" / "structural-exp"

MODELS = ("bttr", "qwen3vl_zero", "qwen3vl_lora")
MODEL_LABELS = {
    "bttr": "M1 BTTR",
    "qwen3vl_zero": "M2 Qwen3-VL zero-shot",
    "qwen3vl_lora": "M3 Qwen3-VL LoRA",
}
SPLITS = ("test2014", "test2016", "test2019")

LOG = logging.getLogger("structural")


@dataclass
class Sample:
    sample_id: str
    split: str
    gold_latex: str
    tags: list[str]


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def symbol_token_string(raw: str) -> str | None:
    """Return a token-separated LaTeX string, or None if the output is invalid.

    CROHME captions put whitespace between symbols, so ``6 4 6`` is three
    symbol nodes while ``646`` is one MathML ``mn`` node.  Pandoc inherits
    that distinction.  To compare symbol graphs rather than formatting, both
    gold and predictions are re-emitted with exactly one space between
    lexical tokens (digits are split by the shared tokenizer).  This is a
    token-preserving normalization: it only inserts separators and never
    reorders or rewrites symbols.
    """
    analysis = analyze_latex(raw)
    if analysis.error:
        return None
    tokens = [token for token in analysis.tokens if not token.isspace()]
    return " ".join(tokens) if tokens else None


def load_manifest(split: str) -> dict[str, Sample]:
    rows = read_jsonl(MANIFESTS / f"{split}.jsonl")
    out: dict[str, Sample] = {}
    for row in rows:
        sample_id = row["sample_id"]
        raw_gold = (row.get("latex_raw") or row.get("latex_target") or "").strip()
        gold = symbol_token_string(raw_gold)
        if gold is None:
            raise ValueError(f"{sample_id}: gold LaTeX failed tokenization")
        out[sample_id] = Sample(
            sample_id=sample_id,
            split=split,
            gold_latex=gold,
            tags=list(row.get("tags") or []),
        )
    return out


def load_predictions(model: str, split: str) -> dict[str, dict]:
    path = RUNS / f"phase5-e1-{model}-{split}" / "predictions.jsonl"
    if not path.is_file():
        raise FileNotFoundError(path)
    return {row["sample_id"]: row for row in read_jsonl(path)}


def build_env(shim_dir: Path) -> dict[str, str]:
    """Build the process-local environment used by the official tools.

    The repository can use either the locally unpacked pandoc/Perl packages in
    ``.cache/phase1/official/local-packages`` or system ``pandoc`` +
    ``XML::LibXML`` installed by the user (see README).
    """
    if not CONVERTER.is_dir() or not (LGEVAL / "bin" / "evaluate").is_file():
        raise FileNotFoundError(
            "Official CROHME tools are missing. Run scripts/setup_symlg_tools.sh "
            "or follow the SymLG section in README.md."
        )
    env = os.environ.copy()
    parts: list[str] = []
    if PANDOC_REAL.is_file():
        shim_dir.mkdir(parents=True, exist_ok=True)
        shim = shim_dir / "pandoc"
        shim.write_text(
            "#!/bin/sh\n"
            'exec "$PANDOC_REAL" --data-dir="$PANDOC_DATA_DIR" "$@"\n',
            encoding="utf-8",
        )
        shim.chmod(0o755)
        parts.append(str(shim_dir))
        env["PANDOC_REAL"] = str(PANDOC_REAL)
        env["PANDOC_DATA_DIR"] = str(PANDOC_DATA)
    if LOCAL_LIB.is_dir():
        env["LD_LIBRARY_PATH"] = os.pathsep.join(
            [str(LOCAL_LIB), env.get("LD_LIBRARY_PATH", "")]
        ).rstrip(os.pathsep)
    perl_paths = [p for p in (LOCAL_PERL5, LOCAL_PERL_ARCH) if p.is_dir()]
    if perl_paths:
        env["PERL5LIB"] = os.pathsep.join(
            [*(str(p) for p in perl_paths), env.get("PERL5LIB", "")]
        ).rstrip(os.pathsep)
    if VENV_BIN.is_dir():
        parts.append(str(VENV_BIN))
    if PANDOC_REAL.parent.is_dir() and PANDOC_REAL.is_file():
        parts.append(str(PANDOC_REAL.parent))
    env["PATH"] = os.pathsep.join(parts + [env.get("PATH", "")])
    env["PYTHONPATH"] = os.pathsep.join(
        [str(OFFICIAL), str(LGEVAL), env.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)
    env["LgEvalDir"] = str(LGEVAL)
    env["CROHMELibDir"] = str(OFFICIAL / "crohmelib")
    return env


def write_tex_inputs(
    directory: Path, texts: dict[str, str], *, wrap_math: bool = True
) -> None:
    """Write one ``<sample_id>.txt`` per formula.

    ``tex2symlg`` invokes Pandoc, which only parses LaTeX when it is inside a
    math delimiter.  The official fixture therefore uses ``$...$``.  Gold and
    predictions are wrapped identically.
    """
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(parents=True)
    for sample_id, text in texts.items():
        value = text.strip()
        if wrap_math:
            value = f"${value}$"
        (directory / f"{sample_id}.txt").write_text(value, encoding="utf-8")


def _valid_lg(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return bool(text.strip()) and "\nO," in "\n" + text and text.lstrip().startswith("#")


def _patch_converter_encoding(converter: Path) -> None:
    """Make the official post-processor tolerate non-UTF-8 LG bytes.

    ``mml2lg.pl`` can emit a Latin-1 byte for a symbol that Pandoc rendered
    from a model's Unicode LaTeX.  The official ``update_nodeTags.py`` opens
    the intermediate LG with the platform default UTF-8 decoder and aborts the
    whole shard, losing every file in it.  Decoding with replacement keeps the
    shard usable; the affected symbol becomes U+FFFD and is still scored.
    """
    path = converter / "update_nodeTags.py"
    text = path.read_text(encoding="utf-8")
    text = text.replace("txt=open(lg)", "txt=open(lg, encoding='utf-8', errors='replace')")
    text = text.replace(
        "for line in open(lg):",
        "for line in open(lg, encoding='utf-8', errors='replace'):",
    )
    text = text.replace(
        "with open(outlg,'w') as out:",
        "with open(outlg,'w',encoding='utf-8',errors='replace') as out:",
    )
    path.write_text(text, encoding="utf-8")


def _run_one_shard(
    *,
    tag: str,
    worker: int,
    files: list[Path],
    work_root: Path,
    env: dict[str, str],
    timeout: int,
) -> tuple[str, list[str], Path]:
    shard_root = work_root / "conv" / tag
    shard_root.mkdir(parents=True, exist_ok=True)
    converter = shard_root / f"converter-{worker}"
    if converter.exists():
        shutil.rmtree(converter)
    shutil.copytree(CONVERTER, converter)
    _patch_converter_encoding(converter)

    shard_in = shard_root / f"in-{worker}"
    shard_out = shard_root / f"out-{worker}"
    for path in (shard_in, shard_out):
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
    for path in files:
        (shard_in / path.name).symlink_to(path)

    log_path = shard_root / f"worker-{worker}.log"
    with log_path.open("w", encoding="utf-8") as log:
        try:
            proc = subprocess.run(
                ["bash", str(converter / "tex2symlg"), str(shard_in), str(shard_out)],
                cwd=converter,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                check=False,
            )
            code = proc.returncode
        except subprocess.TimeoutExpired:
            log.write(f"\nTIMEOUT after {timeout}s\n")
            code = -9
    produced = sorted(p.stem for p in shard_out.glob("*.lg") if _valid_lg(p))
    return tag, produced, log_path


def convert_directory(
    *,
    tag: str,
    tex_dir: Path,
    lg_dir: Path,
    work_root: Path,
    env: dict[str, str],
    jobs: int,
    timeout: int,
) -> dict[str, object]:
    """Convert all ``*.txt`` in ``tex_dir`` and collect valid ``*.lg`` files."""
    files = sorted(tex_dir.glob("*.txt"))
    if lg_dir.exists():
        shutil.rmtree(lg_dir)
    lg_dir.mkdir(parents=True)
    if not files:
        return {"expected": 0, "converted": 0, "missing": [], "logs": []}

    jobs = max(1, min(jobs, len(files)))
    shards: list[list[Path]] = [files[i::jobs] for i in range(jobs)]
    logs: list[Path] = []
    produced: set[str] = set()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [
            pool.submit(
                _run_one_shard,
                tag=tag,
                worker=i,
                files=shard,
                work_root=work_root,
                env=env,
                timeout=timeout,
            )
            for i, shard in enumerate(shards)
        ]
        for future in as_completed(futures):
            _, names, log_path = future.result()
            produced.update(names)
            logs.append(log_path)

    for name in sorted(produced):
        src = next(
            (
                p
                for p in (work_root / "conv" / tag).glob(f"out-*/{name}.lg")
                if p.is_file()
            ),
            None,
        )
        if src is not None:
            shutil.copy2(src, lg_dir / f"{name}.lg")

    expected = {p.stem for p in files}
    converted = {p.stem for p in lg_dir.glob("*.lg")}
    missing = sorted(expected - converted)
    LOG.info(
        "converted %s: %d/%d (missing %d)",
        tag,
        len(converted),
        len(expected),
        len(missing),
    )
    return {
        "expected": len(expected),
        "converted": len(converted),
        "missing": missing,
        "logs": [str(p) for p in logs],
    }


def parse_summary(text: str) -> dict[str, float | int]:
    """Extract the FILES section from an LgEval ``Summary.txt``."""
    start = text.find("****  FILES")
    end = text.find("****  LABEL ERROR")
    if start < 0 or end < 0:
        raise ValueError("LgEval Summary.txt has no FILES section")
    section = text[start:end]
    lines = section.splitlines()

    def find(prefix: str, *, final: bool = False) -> dict[str, float | int] | None:
        for line in lines:
            stripped = line.lstrip()
            if final:
                if not stripped.startswith(prefix) or "*Final" not in line:
                    continue
            elif not stripped.startswith(prefix):
                continue
            match = re.match(
                rf"\s*{re.escape(prefix)}\s+([\d.]+)\s+(\d+)\s+(\d+)\s+(\d+)",
                line,
            )
            if match:
                return {
                    "rate": float(match.group(1)),
                    "total": int(match.group(2)),
                    "correct": int(match.group(3)),
                    "errors": int(match.group(4)),
                }
        return None

    structure = find("Structure")
    final = find("+ Classes", final=True)
    objects = find("Objects")
    relations = find("Relations")
    if not all((structure, final, objects, relations)):
        raise ValueError(f"Could not parse FILES metrics:\n{section}")
    return {
        "structure_rate": structure["rate"],
        "structure_total": structure["total"],
        "structure_correct": structure["correct"],
        "official_exp_rate": final["rate"],
        "official_total": final["total"],
        "official_correct": final["correct"],
        "objects_rate": objects["rate"],
        "relations_rate": relations["rate"],
    }


def run_evaluate(
    *,
    model: str,
    split: str,
    pred_dir: Path,
    gold_dir: Path,
    work_root: Path,
    env: dict[str, str],
) -> dict[str, object]:
    eval_dir = work_root / "eval" / f"{model}-{split}"
    if eval_dir.exists():
        shutil.rmtree(eval_dir)
    eval_dir.mkdir(parents=True)
    log_path = eval_dir / "evaluate.log"
    with log_path.open("w", encoding="utf-8") as log:
        proc = subprocess.run(
            ["bash", str(LGEVAL / "bin" / "evaluate"), str(pred_dir), str(gold_dir)],
            cwd=eval_dir,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    results = eval_dir / f"Results_{pred_dir.name}"
    summary_path = results / "Summary.txt"
    correct_path = results / "Correct.csv"
    if proc.returncode != 0 or not summary_path.is_file() or not correct_path.is_file():
        raise RuntimeError(
            f"LgEval failed for {model}/{split}; see {log_path}"
        )

    summary = parse_summary(summary_path.read_text(encoding="utf-8", errors="replace"))
    per_sample: dict[str, bool] = {}
    for line in correct_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        path_text, _, result = line.rpartition(",")
        sample_id = Path(path_text.strip()).stem
        per_sample[sample_id] = result.strip() == "Correct"

    if len(per_sample) != int(summary["official_total"]):
        raise RuntimeError(
            f"Correct.csv has {len(per_sample)} rows but Summary total is "
            f"{summary['official_total']} for {model}/{split}"
        )
    if sum(per_sample.values()) != int(summary["official_correct"]):
        raise RuntimeError(
            f"Correct.csv has {sum(per_sample.values())} correct but Summary "
            f"reports {summary['official_correct']} for {model}/{split}"
        )
    return {
        **summary,
        "per_sample": per_sample,
        "eval_dir": str(eval_dir),
        "log": str(log_path),
    }


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", default=list(MODELS), choices=MODELS)
    parser.add_argument("--splits", nargs="+", default=list(SPLITS), choices=SPLITS)
    parser.add_argument("--jobs", type=int, default=8, help="parallel conversion workers")
    parser.add_argument("--timeout", type=int, default=900, help="per-shard timeout (s)")
    parser.add_argument(
        "--reuse-conversion",
        action="store_true",
        help="reuse existing SymLG directories when present",
    )
    parser.add_argument(
        "--reuse-eval",
        action="store_true",
        help="reuse existing LgEval result directories when present",
    )
    args = parser.parse_args()

    SUMMARY.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    log_path = REPORTS / "structural_exp_rate.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_path, mode="w", encoding="utf-8"),
        ],
    )

    env = build_env(WORK / "bin")
    LOG.info("official converter: %s", CONVERTER)
    LOG.info("official LgEval: %s", LGEVAL)
    LOG.info("pandoc: %s", PANDOC_REAL)
    LOG.info("workers: %d", args.jobs)

    manifests = {split: load_manifest(split) for split in args.splits}
    gold_lg: dict[str, Path] = {}
    gold_meta: dict[str, dict] = {}

    for split in args.splits:
        samples = manifests[split]
        tex_dir = WORK / "tex" / "gold" / split
        out_dir = WORK / "lg" / "gold" / split
        write_tex_inputs(
            tex_dir, {sid: sample.gold_latex for sid, sample in samples.items()}
        )
        if args.reuse_conversion and out_dir.is_dir() and any(out_dir.iterdir()):
            expected = {p.stem for p in tex_dir.glob("*.txt")}
            converted = {p.stem for p in out_dir.glob("*.lg") if _valid_lg(p)}
            meta = {
                "expected": len(expected),
                "converted": len(converted),
                "missing": sorted(expected - converted),
                "logs": [],
            }
            LOG.info("reused gold SymLG for %s", split)
        else:
            meta = convert_directory(
                tag=f"gold-{split}",
                tex_dir=tex_dir,
                lg_dir=out_dir,
                work_root=WORK,
                env=env,
                jobs=args.jobs,
                timeout=args.timeout,
            )
        gold_lg[split] = out_dir
        gold_meta[split] = meta

    rows: list[dict] = []
    per_sample_rows: list[dict] = []
    failures: list[dict] = []
    eval_logs: list[str] = []

    for model in args.models:
        for split in args.splits:
            samples = manifests[split]
            preds = load_predictions(model, split)
            missing_pred_rows = sorted(set(samples) - set(preds))
            if missing_pred_rows:
                raise RuntimeError(
                    f"{model}/{split}: {len(missing_pred_rows)} manifest samples "
                    "have no prediction row"
                )

            valid_texts: dict[str, str] = {}
            invalid_ids: list[str] = []
            for sid in samples:
                pred = preds[sid]
                # Use the model's own token sequence, not latex_pred: the
                # latter concatenates adjacent tokens (e.g. digits), which
                # changes the SymLG object graph.
                text = symbol_token_string(pred.get("raw_output") or "")
                if pred.get("status") == "ok" and text:
                    valid_texts[sid] = text
                else:
                    invalid_ids.append(sid)

            tag = f"{model}-{split}"
            tex_dir = WORK / "tex" / "pred" / tag
            out_dir = WORK / "lg" / "pred" / tag
            write_tex_inputs(tex_dir, valid_texts)
            if args.reuse_conversion and out_dir.is_dir() and any(out_dir.iterdir()):
                expected = {p.stem for p in tex_dir.glob("*.txt")}
                converted = {p.stem for p in out_dir.glob("*.lg") if _valid_lg(p)}
                conv = {
                    "expected": len(expected),
                    "converted": len(converted),
                    "missing": sorted(expected - converted),
                    "logs": [],
                }
                LOG.info("reused prediction SymLG for %s", tag)
            else:
                conv = convert_directory(
                    tag=tag,
                    tex_dir=tex_dir,
                    lg_dir=out_dir,
                    work_root=WORK,
                    env=env,
                    jobs=args.jobs,
                    timeout=args.timeout,
                )
            for sid in conv["missing"]:  # type: ignore[index]
                failures.append(
                    {
                        "model": model,
                        "split": split,
                        "sample_id": sid,
                        "reason": "tex2symlg_no_output",
                    }
                )
            for sid in invalid_ids:
                failures.append(
                    {
                        "model": model,
                        "split": split,
                        "sample_id": sid,
                        "reason": "invalid_prediction_status",
                    }
                )

            eval_path = (
                WORK
                / "eval"
                / f"{model}-{split}"
                / f"Results_{out_dir.name}"
                / "Summary.txt"
            )
            if args.reuse_eval and eval_path.is_file():
                eval_dir = eval_path.parent
                summary = parse_summary(eval_path.read_text(encoding="utf-8", errors="replace"))
                per_sample: dict[str, bool] = {}
                for line in (eval_dir / "Correct.csv").read_text(
                    encoding="utf-8", errors="replace"
                ).splitlines():
                    if not line.strip():
                        continue
                    path_text, _, result = line.rpartition(",")
                    per_sample[Path(path_text.strip()).stem] = result.strip() == "Correct"
                evaluated = {
                    **summary,
                    "per_sample": per_sample,
                    "eval_dir": str(eval_dir),
                    "log": str(eval_dir / "evaluate.log"),
                }
                LOG.info("reused LgEval for %s", tag)
            else:
                evaluated = run_evaluate(
                    model=model,
                    split=split,
                    pred_dir=out_dir,
                    gold_dir=gold_lg[split],
                    work_root=WORK,
                    env=env,
                )
            eval_logs.append(str(evaluated["log"]))

            gold_info = gold_meta[split]
            n_gold = int(gold_info["converted"])  # type: ignore[arg-type]
            n_expected = len(samples)
            n_valid = len(valid_texts)
            n_converted_pred = int(conv["converted"])  # type: ignore[arg-type]

            # Cross-check against the frozen layer-A Norm-EM sample decisions.
            scored_path = (
                RUNS
                / f"phase5-e1-{model}-{split}"
                / "scored"
                / "sample_metrics.jsonl"
            )
            norm_map: dict[str, bool] = {}
            if scored_path.is_file():
                norm_map = {
                    row["sample_id"]: bool(row.get("norm_match"))
                    for row in read_jsonl(scored_path)
                }
            correct_map = evaluated["per_sample"]  # type: ignore[assignment]
            eval_ids = sorted(correct_map)
            both = sum(
                1
                for sid in eval_ids
                if correct_map.get(sid) and norm_map.get(sid, False)
            )
            norm_only = sum(
                1
                for sid in eval_ids
                if norm_map.get(sid, False) and not correct_map.get(sid)
            )
            official_only = sum(
                1
                for sid in eval_ids
                if correct_map.get(sid) and not norm_map.get(sid, False)
            )
            neither = len(eval_ids) - both - norm_only - official_only
            row = {
                "model": model,
                "model_label": MODEL_LABELS.get(model, model),
                "split": split,
                "n_manifest": n_expected,
                "n_gold_symlg": n_gold,
                "n_valid_predictions": n_valid,
                "n_invalid_predictions": len(invalid_ids),
                "n_pred_symlg": n_converted_pred,
                "n_pred_conversion_failed": len(conv["missing"]),  # type: ignore[index]
                "official_exp_rate": (
                    evaluated["official_correct"] / evaluated["official_total"]
                    if evaluated["official_total"]
                    else 0.0
                ),
                "lgeval_official_rate_pct": evaluated["official_exp_rate"],
                "official_correct": evaluated["official_correct"],
                "official_total": evaluated["official_total"],
                "structure_rate": (
                    evaluated["structure_correct"] / evaluated["structure_total"]
                    if evaluated["structure_total"]
                    else 0.0
                ),
                "lgeval_structure_rate_pct": evaluated["structure_rate"],
                "structure_correct": evaluated["structure_correct"],
                "structure_total": evaluated["structure_total"],
                "objects_rate": evaluated["objects_rate"] / 100.0,
                "relations_rate": evaluated["relations_rate"] / 100.0,
                "gold_coverage": n_gold / n_expected if n_expected else 0.0,
                "pred_symlg_coverage": n_converted_pred / n_expected if n_expected else 0.0,
                "norm_em_correct_on_eval": sum(
                    bool(norm_map.get(sid)) for sid in eval_ids
                ),
                "both_correct": both,
                "norm_only": norm_only,
                "official_only": official_only,
                "neither_correct": neither,
            }
            rows.append(row)

            correct_map = evaluated["per_sample"]  # type: ignore[assignment]
            for sid in samples:
                per_sample_rows.append(
                    {
                        "model": model,
                        "split": split,
                        "sample_id": sid,
                        "evaluated": int(sid in correct_map),
                        "official_correct": int(bool(correct_map.get(sid, False))),
                        "tags": "|".join(samples[sid].tags),
                    }
                )

    # Micro aggregate per model over the evaluated splits.
    aggregates: list[dict] = []
    for model in args.models:
        model_rows = [row for row in rows if row["model"] == model]
        total = sum(int(row["official_total"]) for row in model_rows)
        correct = sum(int(row["official_correct"]) for row in model_rows)
        s_total = sum(int(row["structure_total"]) for row in model_rows)
        s_correct = sum(int(row["structure_correct"]) for row in model_rows)
        aggregates.append(
            {
                "model": model,
                "model_label": MODEL_LABELS.get(model, model),
                "splits": len(model_rows),
                "n": total,
                "official_exp_rate": correct / total if total else 0.0,
                "official_correct": correct,
                "structure_rate": s_correct / s_total if s_total else 0.0,
                "structure_correct": s_correct,
            }
        )

    generated = datetime.now(timezone.utc).isoformat()
    payload = {
        "generated_at": generated,
        "purpose": "official_symlg_structural_exp_rate",
        "model_inference": "none; frozen E1 predictions reused",
        "protocol": {
            "gold": (
                "official CROHME caption LaTeX from data/manifests/test*.jsonl "
                "latex_raw, re-emitted as one space between lexical tokens"
            ),
            "prediction": (
                "frozen E1 raw_output where status == ok, re-emitted as one "
                "space between lexical tokens (latex_pred is not used because "
                "it concatenates adjacent symbols); invalid outputs incorrect"
            ),
            "conversion": (
                "CROHME 2019 convert2symLG tex2symlg; token-separated LaTeX "
                "wrapped as $...$ so adjacent digits/letters remain separate "
                "SymLG nodes"
            ),
            "evaluation": "LgEval evaluate output-vs-gold SymLG directories",
            "official_exp_rate": "LgEval FILES Structure + Classes (*Final), percent / 100",
            "structure_only_rate": "LgEval FILES Structure (symbol classes ignored)",
            "failure_policy": (
                "invalid prediction status or tex2symlg failure counts as incorrect; "
                "LgEval counts missing output files as incorrect"
            ),
            "gold_source_caveat": (
                "BTTR distribution has caption.txt only (no InkML/LG). "
                "Gold SymLG is generated from the official caption LaTeX with the "
                "official converter; this is the gold-LaTeX SymLG protocol, not an "
                "independent InkML-derived graph evaluation."
            ),
        },
        "toolchain": {
            "converter": str(CONVERTER),
            "lgeval": str(LGEVAL),
            "lgeval_commit": "c94f6dd2d965bb8faabf0680d1a4fde7761d76cc",
            "msg_debug_commit": "dbadd74ef1f6c06129e0361be03d47a7ceab7c43",
            "pandoc": str(PANDOC_REAL),
            "pandoc_version": "2.9.2.1",
        },
        "gold_conversion": gold_meta,
        "results": rows,
        "aggregate": aggregates,
        "eval_logs": eval_logs,
        "conversion_logs": sorted(
            str(p) for p in (WORK / "conv").glob("*/worker-*.log")
        ),
    }

    json_path = SUMMARY / "structural_exp_rate.json"
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(
        SUMMARY / "structural_exp_rate.csv",
        rows,
        [
            "model",
            "model_label",
            "split",
            "n_manifest",
            "n_gold_symlg",
            "n_valid_predictions",
            "n_invalid_predictions",
            "n_pred_symlg",
            "n_pred_conversion_failed",
            "official_exp_rate",
            "lgeval_official_rate_pct",
            "official_correct",
            "official_total",
            "structure_rate",
            "lgeval_structure_rate_pct",
            "structure_correct",
            "structure_total",
            "objects_rate",
            "relations_rate",
            "gold_coverage",
            "pred_symlg_coverage",
            "norm_em_correct_on_eval",
            "both_correct",
            "norm_only",
            "official_only",
            "neither_correct",
        ],
    )
    write_csv(
        SUMMARY / "structural_exp_rate_samples.csv",
        per_sample_rows,
        ["model", "split", "sample_id", "evaluated", "official_correct", "tags"],
    )
    write_csv(
        SUMMARY / "structural_exp_rate_conversion_failures.csv",
        failures,
        ["model", "split", "sample_id", "reason"],
    )

    # Human-readable report.
    lines = [
        "# 官方 SymLG 结构 ExpRate（冻结 E1 预测）",
        "",
        f"生成时间：{generated}",
        "",
        "## 口径",
        "",
        "- 不重新推理；读取 `results/runs/phase5-e1-*/predictions.jsonl` 的冻结预测。",
        "- Gold 使用 `data/manifests/test*.jsonl` 中的官方 caption LaTeX（`latex_raw`）。",
        "- 预测使用模型的 `raw_output`，不是会合并相邻符号的 `latex_pred`；两者都按共享 tokenizer 重新输出为“token 间一个空格”的形式，使 `6 4 6` 保持 3 个符号节点，而不是合并成 `646`。这是保 token 的格式规范化，不改变公式内容。",
        "- Gold 与预测分别经官方 `convert2symLG/tex2symlg` 转为 SymLG，再由 LgEval `evaluate` 比较。",
        "- `ExpRate` 取 LgEval `FILES / Structure + Classes (*Final)`；`Structure` 行单独列为“仅结构”率。",
        "- `status != ok` 的预测记为错误；合法预测但 `tex2symlg` 无法生成 SymLG 也记为错误。LgEval 对缺失输出文件同样记为错误。",
        "- **Gold 来源限制**：BTTR 数据包只有 `caption.txt`，没有 InkML/LG。因此本表是官方转换器下的 **gold-LaTeX SymLG 协议**，不是从 InkML 独立重建真值图；报告中必须保留此限定。",
        "",
        "## 逐 split 结果",
        "",
        "| 模型 | Split | N | 官方 ExpRate | 仅结构率 | Objects | Relations | Gold SymLG | 预测 SymLG | 转换失败 | 无效预测 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        lines.append(
            f"| {row['model_label']} | {row['split']} | {row['official_total']} | "
            f"{100*row['official_exp_rate']:.2f}% | {100*row['structure_rate']:.2f}% | "
            f"{100*row['objects_rate']:.2f}% | {100*row['relations_rate']:.2f}% | "
            f"{row['n_gold_symlg']}/{row['n_manifest']} | "
            f"{row['n_pred_symlg']}/{row['n_manifest']} | "
            f"{row['n_pred_conversion_failed']} | {row['n_invalid_predictions']} |"
        )
    lines += [
        "",
        "## 与 Norm-EM 的逐样本一致性",
        "",
        "| 模型 | Split | 两者都对 | 仅 Norm-EM | 仅 SymLG | 都错 |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        lines.append(
            f"| {row['model_label']} | {row['split']} | {row['both_correct']} | "
            f"{row['norm_only']} | {row['official_only']} | {row['neither_correct']} |"
        )
    lines += [
        "",
        "“仅 Norm-EM”表示词法 token 完全相同但 SymLG 图不同（例如括号/结合方式导致的结构差异）；"
        "“仅 SymLG”表示词法不同但符号图相同（例如单 token 花括号、空格、`6 4 6` 与 `646` 的符号切分）。"
        "两者是不同口径，不能用一方替代另一方。",
        "",
        "## 跨 split 微平均",
        "",
        "| 模型 | N | 官方 ExpRate | 仅结构率 |",
        "| --- | ---: | ---: | ---: |",
    ]
    for row in aggregates:
        lines.append(
            f"| {row['model_label']} | {row['n']} | "
            f"{100*row['official_exp_rate']:.2f}% | {100*row['structure_rate']:.2f}% |"
        )
    lines += ["", "## Gold 转换失败", ""]
    any_gold_missing = False
    for split in args.splits:
        meta = gold_meta.get(split, {})
        missing = list(meta.get("missing") or [])  # type: ignore[arg-type]
        if missing:
            any_gold_missing = True
            lines.append(
                f"- `{split}`：{len(missing)} 条官方 caption 无法被 `tex2symlg` "
                f"解析，已从官方分母排除：{', '.join(f'`{sid}`' for sid in missing)}"
            )
    if not any_gold_missing:
        lines.append("- 所有 gold caption 均成功转换。")
    lines += [
        "",
        "预测端的无效状态和转换失败不排除，按官方失败策略计错；逐条原因见 "
        "`results/summary/structural_exp_rate_conversion_failures.csv`。",
        "",
        "## 与 Norm-EM 的关系",
        "",
        "官方 SymLG 指标比较的是符号树结构与关系，不是层 A 的 `latex-v2-strict` 词法规范化精确匹配。两者不能混为同一指标；本表单独报告。若官方率与 Norm-EM 接近，只能说明两种口径在该数据上趋势一致，不能互相替代。",
        "",
        "## 产物",
        "",
        f"- `{json_path.relative_to(ROOT)}`",
        "- `results/summary/structural_exp_rate.csv`",
        "- `results/summary/structural_exp_rate_samples.csv`",
        "- `results/summary/structural_exp_rate_conversion_failures.csv`",
        f"- `{log_path.relative_to(ROOT)}`",
        "",
    ]
    report_path = REPORTS / "structural_exp_rate.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")

    LOG.info("wrote %s", json_path)
    LOG.info("wrote %s", report_path)
    for row in rows:
        LOG.info(
            "%s/%s: official ExpRate %.2f%%, structure %.2f%%, pred SymLG %d/%d",
            row["model"],
            row["split"],
            100 * row["official_exp_rate"],
            100 * row["structure_rate"],
            row["n_pred_symlg"],
            row["n_manifest"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
