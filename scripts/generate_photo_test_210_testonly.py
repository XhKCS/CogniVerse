#!/usr/bin/env python3
"""Generate a 210-formula, training-disjoint photo prompt list from CROHME test.

Purpose: a supplementary real-photo test whose formulas are **not** in the
adapter's training pool and are outside the 490-item catalogue.  It is only a
prompt list; no images are imported and no model is run here.

Rules:
  - source: official CROHME test2014/test2016/test2019 labels;
  - exclude canonical labels present in the teammate adapter train/val/dev
    manifests and in this repository's train/val;
  - single-line only: reject matrix/cases/array/aligned/multline/substack,
    ``\\\\``/``\\cr``/``\\newline`` and other multi-row constructs;
  - every token must be in the frozen BTTR vocab;
  - 6-35 tokens, one representative per alphanumeric structural shape;
  - 7 members x 30 formulas, and 7 categories x 30 formulas.

Outputs:
  data/photo_test/testonly_210/formulas.json
  docs/photo_test_testonly_210.md
"""

from __future__ import annotations

import gzip
import json
import random
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from cogniverse.common.latex import analyze_latex, structure

ROOT = Path(__file__).resolve().parents[1]
TEST_SPLITS = ("test2014", "test2016", "test2019")
ADAPTER = ROOT.parent / "cv_bundle" / "manifests"
JSON_OUT = ROOT / "data/photo_test/testonly_210/formulas.json"
MD_OUT = ROOT / "docs/photo_test_testonly_210.md"
CATEGORY_NAMES = {
    "A": "分式与分式运算",
    "B": "根式与幂",
    "C": "上下标与求和/积分",
    "D": "上标与指数",
    "E": "下标与基础方程",
    "F": "复杂嵌套",
    "G": "基础表达式与不等式",
}
MEMBERS = 7
PER_MEMBER = 30
CATEGORIES = tuple(CATEGORY_NAMES)
SEED = 20261212
MIN_TOKENS = 6
MAX_TOKENS = 35
GREEK = {
    "\\alpha", "\\beta", "\\gamma", "\\delta", "\\Delta",
    "\\theta", "\\lambda", "\\mu", "\\phi", "\\sigma", "\\pi",
}
# Official-test labels that are malformed, trivial, or clearly false as
# stand-alone formulas.  Keep this list explicit and reproducible.
MANUAL_BLOCKLIST = {
    "x_{1}+ix_{2}=(x_{1}+ix_{2})+1",
    "q_{=}q_{1}q_{2}",
    "v^{2}-v_{v}^{2}=v_{v}^{2}",
    "\\cos f(0)=\\cos f(\\pi)=\\pm1",
    "\\cos f(0)=-\\cos f(\\pi)=\\pm1",
    "X^{6789}=-X^{6789}",
    "a^{2}+ab+ba+b^{2}=a+b",
    "8n-8=8-8=0",
    "x^{u}dx^{u}=dx^{u}x^{e}",
    "[x^{(4)}]^{-1}d[x^{(4)}]",
    "2[y]=3[x]=[t]",
    "nmax=\\infty",
    "\\frac{m}{mm}",
    "\\frac{(X)(X)(X)(X)(X)}{(X)}",
    "S_{14}=\\{3\\}\\{5\\}\\{7\\}\\{9\\}",
    "x[\\infty]=\\lim_{z\\rightarrow1(z-1)x(z)}",
    "q^{\\frac}{1}{2}-q^{-\\frac{1}{2}}",
    "a^{2}+a=a^{2}+a+1-1=-1",
    "\\sqrt{x}\\sqrt{y}=\\sqrt{x}y",
    "z=\\frac{1}{\\sqrt{2}}=(x+iy)",
    "(a+x)-(b+y)=(a-b)",
    "\\sin x-\\sin y=2\\cos(\\frac{x+y}{2})",
    "\\sum_{n}\\int dx",
    "tgh=gh_{1}+gh_{2}+gh_{3}",
    "cc(ca)",
    "a^{a}(x)a_{a}(x)",
    "CH_{2}=CHCH_{2}CH_{2}CH_{3}",
    "xdy=qdyx+(q^{2}-1)dxy",
    "(a-b)-(k-b-c)\\times(a-b)=(a-k+c)\\times(a-b)",
}
MULTILINE_MARKERS = (
    "\\begin",
    "\\end",
    "\\\\",
    "\\cr",
    "\\newline",
    "matrix",
    "cases",
    "array",
    "aligned",
    "gathered",
    "split",
    "multline",
    "substack",
)
MULTILINE_TOKENS = {
    "\\\\",
    "\\cr",
    "\\newline",
    "\\begin",
    "\\end",
    "matrix",
    "cases",
    "array",
    "aligned",
    "gathered",
    "split",
    "multline",
    "substack",
}


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def read_gz_jsonl(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def bttr_vocab() -> set[str]:
    path = ROOT / "third_party/BTTR/bttr/datamodule/dictionary.txt"
    return {line.strip() for line in path.read_text().splitlines() if line.strip()}


def category(tags: list[str]) -> str:
    if "nested" in tags:
        return "F"
    if "integral_sum" in tags:
        return "C"
    if "root" in tags:
        return "B"
    if "fraction" in tags:
        return "A"
    if "superscript" in tags:
        return "D"
    if "subscript" in tags:
        return "E"
    return "G"


def shape(tokens: tuple[str, ...]) -> str:
    """Collapse single-character variables/digits; keep control words/structure."""
    return " ".join(
        "#" if re.fullmatch(r"[A-Za-z0-9]", token) else token for token in tokens
    )


def collapse_single_token_braces(tokens: list[str]) -> tuple[str, ...]:
    """Collapse ``{x}`` to ``x`` for near-duplicate detection only."""
    depth = 0
    for token in tokens:
        depth += (token == "{") - (token == "}")
        if depth < 0:
            return tuple(tokens)
    if depth:
        return tuple(tokens)
    changed = True
    while changed:
        changed = False
        out: list[str] = []
        index = 0
        while index < len(tokens):
            if (
                tokens[index] == "{"
                and index + 2 < len(tokens)
                and tokens[index + 1] not in {"{", "}"}
                and tokens[index + 2] == "}"
            ):
                out.append(tokens[index + 1])
                index += 3
                changed = True
            else:
                out.append(tokens[index])
                index += 1
        tokens = out
    return tuple(tokens)


def dedupe_shape(tokens: tuple[str, ...]) -> str:
    """Shape key that also ignores layout controls/single-token braces."""
    normalized = [
        token for token in tokens if token not in {"\\left", "\\right", "\\limits"}
    ]
    return shape(collapse_single_token_braces(normalized))


def canonical_labels(rows: list[dict], key: str) -> set[str]:
    return {analyze_latex(row[key]).latex for row in rows}


def load_excluded_labels() -> tuple[set[str], dict]:
    """Everything a model has been trained on or used for model selection.

    The user's requirement is adapter-train disjoint.  We additionally exclude
    adapter val/dev and the repository's train/val so the list is also disjoint
    from M1's training/selection pools.
    """
    if not (ADAPTER / "train.jsonl.gz").is_file():
        raise FileNotFoundError(f"adapter manifest not found: {ADAPTER}")
    adapter_train = read_gz_jsonl(ADAPTER / "train.jsonl.gz")
    adapter_val = read_gz_jsonl(ADAPTER / "val.jsonl.gz")
    adapter_dev = read_gz_jsonl(ADAPTER / "dev_prompt.jsonl.gz")
    repo_train = read_jsonl(ROOT / "data/manifests/train.jsonl")
    repo_val = read_jsonl(ROOT / "data/manifests/val.jsonl")
    labels = set()
    labels |= canonical_labels(adapter_train, "gt")
    labels |= canonical_labels(adapter_val, "gt")
    labels |= canonical_labels(adapter_dev, "gt")
    labels |= canonical_labels(repo_train, "latex_target")
    labels |= canonical_labels(repo_val, "latex_target")
    return labels, {
        "adapter_train": len(adapter_train),
        "adapter_val": len(adapter_val),
        "adapter_dev_prompt": len(adapter_dev),
        "repo_train": len(repo_train),
        "repo_val": len(repo_val),
    }


def has_variable(tokens: tuple[str, ...]) -> bool:
    return any(re.fullmatch(r"[A-Za-z]", token) or token in GREEK for token in tokens)


def longest_letter_run(tokens: tuple[str, ...]) -> int:
    """Longest run of plain single-letter tokens, used to reject prose."""
    best = current = 0
    for token in tokens:
        if re.fullmatch(r"[A-Za-z]", token):
            current += 1
            best = max(best, current)
        else:
            current = 0
    return best


def load_candidates(
    vocabulary: set[str], excluded: set[str], blocklist: set[str]
) -> tuple[dict[str, dict], dict]:
    """Return one representative per structural shape, keyed by shape."""
    rejected = Counter()
    by_shape: dict[str, dict] = {}
    for split in TEST_SPLITS:
        for row in read_jsonl(ROOT / "data/manifests" / f"{split}.jsonl"):
            raw = row["latex_target"]
            analysis = analyze_latex(raw)
            if analysis.error:
                rejected["parse"] += 1
                continue
            target = analysis.latex
            if target in excluded:
                rejected["train_or_selection_overlap"] += 1
                continue
            if target in blocklist:
                rejected["quality_blocklist"] += 1
                continue
            if not (MIN_TOKENS <= len(analysis.tokens) <= MAX_TOKENS):
                rejected["length"] += 1
                continue
            if not has_variable(analysis.tokens):
                rejected["no_variable"] += 1
                continue
            if "." in target or "," in target:
                rejected["decimal_or_comma"] += 1
                continue
            if "\\cdots" in target or "\\ldots" in target:
                rejected["ellipsis"] += 1
                continue
            if longest_letter_run(analysis.tokens) >= 5:
                rejected["prose_run"] += 1
                continue
            if "\\int" in target and "d" not in target:
                rejected["incomplete_integral"] += 1
                continue
            if re.search(r"[_^]\s*\{?\s*=", target) or "=\\}" in target:
                rejected["relation_in_script"] += 1
                continue
            if re.search(r"\\frac\s*\}\s*\{", target) or re.search(r"\\frac\s*\{\s*\}", target):
                rejected["malformed_frac"] += 1
                continue
            if any(marker in target for marker in MULTILINE_MARKERS):
                rejected["multiline_marker"] += 1
                continue
            if any(token in MULTILINE_TOKENS for token in analysis.tokens):
                rejected["multiline_token"] += 1
                continue
            if set(analysis.tokens) - vocabulary:
                rejected["out_of_bttr_vocab"] += 1
                continue
            shape_key = dedupe_shape(analysis.tokens)
            candidate = {
                "number": None,
                "member": None,
                "category": CATEGORY_NAMES[category(structure(analysis.tokens))],
                "category_key": category(structure(analysis.tokens)),
                "latex": target,
                "tokens": list(analysis.tokens),
                "tags": list(structure(analysis.tokens)),
                "shape": shape_key,
                "token_count": len(analysis.tokens),
                "source_splits": [split],
                "source_sample_ids": [row["sample_id"]],
            }
            old = by_shape.get(shape_key)
            if old is None:
                by_shape[shape_key] = candidate
            else:
                # Keep one representative per shape; retain provenance of both.
                if split not in old["source_splits"]:
                    old["source_splits"].append(split)
                old["source_sample_ids"].append(row["sample_id"])
    return by_shape, dict(rejected)


def choose_per_category(
    by_shape: dict[str, dict], seed: int
) -> tuple[dict[str, list[dict]], dict]:
    """Pick exactly 30 distinct shapes in every category."""
    pools: dict[str, list[dict]] = defaultdict(list)
    for candidate in by_shape.values():
        pools[candidate["category_key"]].append(candidate)
    selected: dict[str, list[dict]] = {}
    stats = {}
    for index, key in enumerate(CATEGORIES):
        pool = sorted(pools[key], key=lambda row: (row["token_count"], row["latex"]))
        if len(pool) < PER_MEMBER:
            raise ValueError(f"category {key} has only {len(pool)} shapes; need {PER_MEMBER}")
        rng = random.Random(seed + index)
        rng.shuffle(pool)
        # Keep one shape each; shuffle already guarantees structural variety.
        selected[key] = pool[:PER_MEMBER]
        stats[key] = {
            "available_shapes": len(pool),
            "selected": PER_MEMBER,
            "category": CATEGORY_NAMES[key],
        }
    return selected, stats


def member_counts() -> dict[int, dict[str, int]]:
    """7x7 counts: each member 30 formulas, each category 30 formulas.

    Base 4 per category; each member gets a 5 in its own category and the next
    cyclic category.  Row and column sums are both 30.
    """
    counts = {}
    for member in range(1, MEMBERS + 1):
        row = {key: 4 for key in CATEGORIES}
        row[CATEGORIES[member - 1]] += 1
        row[CATEGORIES[member % MEMBERS]] += 1
        counts[member] = row
        assert sum(row.values()) == PER_MEMBER
    for key in CATEGORIES:
        assert sum(counts[m][key] for m in counts) == PER_MEMBER
    return counts


def main() -> None:
    vocabulary = bttr_vocab()
    excluded, excluded_stats = load_excluded_labels()
    blocklist_payload = json.loads(
        (ROOT / "data/photo_test/formulas_490.json").read_text(encoding="utf-8")
    ).get("quality_blocklist", [])
    blocklist = {analyze_latex(row["latex"]).latex for row in blocklist_payload}
    blocklist |= {analyze_latex(row).latex for row in MANUAL_BLOCKLIST}
    manual_payload = [
        {
            "latex": analyze_latex(row).latex,
            "reason": "manual review: malformed, trivial, or misleading as a stand-alone formula",
        }
        for row in sorted(MANUAL_BLOCKLIST)
    ]
    by_shape, rejected = load_candidates(vocabulary, excluded, blocklist)
    selected, category_stats = choose_per_category(by_shape, SEED)
    counts = member_counts()

    # Partition each category's 30 formulas across members, then assign global
    # numbers in member blocks: 1-30, 31-60, ..., 181-210.
    formulas: list[dict] = []
    for member in range(1, MEMBERS + 1):
        start = (member - 1) * PER_MEMBER + 1
        member_rows = []
        for key in CATEGORIES:
            take = counts[member][key]
            if not selected[key]:
                raise ValueError(f"category {key} exhausted for member {member}")
            member_rows.extend(selected[key][:take])
            selected[key] = selected[key][take:]
        if len(member_rows) != PER_MEMBER:
            raise ValueError(f"member {member} got {len(member_rows)} formulas")
        for offset, row in enumerate(member_rows):
            row = dict(row)
            row["number"] = start + offset
            row["member"] = member
            formulas.append(row)
    for key in CATEGORIES:
        if selected[key]:
            raise ValueError(f"category {key} has {len(selected[key])} unused formulas")

    # Hard validation: uniqueness, structural dedupe, no training overlap,
    # no multiline, vocab, length, and 7x30 / 7x30 balance.
    if len(formulas) != MEMBERS * PER_MEMBER:
        raise ValueError(f"expected {MEMBERS * PER_MEMBER} formulas, got {len(formulas)}")
    if len({row["latex"] for row in formulas}) != len(formulas):
        raise ValueError("duplicate formula label")
    if len({row["shape"] for row in formulas}) != len(formulas):
        raise ValueError("duplicate structural shape")
    if any(row["latex"] in excluded for row in formulas):
        raise ValueError("selected formula overlaps a training/selection pool")
    if any(any(marker in row["latex"] for marker in MULTILINE_MARKERS) for row in formulas):
        raise ValueError("multiline formula leaked")
    if any(set(row["tokens"]) - vocabulary for row in formulas):
        raise ValueError("OOV token leaked")
    if any(not (MIN_TOKENS <= row["token_count"] <= MAX_TOKENS) for row in formulas):
        raise ValueError("length filter leaked")
    if Counter(row["member"] for row in formulas) != Counter({m: PER_MEMBER for m in range(1, 8)}):
        raise ValueError("member balance failed")
    if Counter(row["category_key"] for row in formulas) != Counter({k: PER_MEMBER for k in CATEGORIES}):
        raise ValueError("category balance failed")

    formulas.sort(key=lambda row: row["number"])
    payload = {
        "schema": "cogniverse-photo-test-testonly-210-v1",
        "created_at": datetime.now(UTC).isoformat(),
        "description": (
            "210 held-out CROHME official-test formulas for a supplementary "
            "real-photo test; 7 members x 30; single-line and BTTR-vocab only."
        ),
        "source": {
            "split": list(TEST_SPLITS),
            "official_test_images_used": False,
            "official_test_labels_used": True,
            "excluded": (
                "adapter train/val/dev_prompt and repository train/val labels"
            ),
            "purpose": "test_only; do not train, tune, or select checkpoints on this list",
        },
        "excluded_pool": excluded_stats,
        "filters": {
            "min_tokens": MIN_TOKENS,
            "max_tokens": MAX_TOKENS,
            "bttr_vocab_size": len(vocabulary),
            "multiline_markers": list(MULTILINE_MARKERS),
            "multiline_tokens": sorted(MULTILINE_TOKENS),
            "one_formula_per_structural_shape": True,
            "dedupe_ignores_single_token_braces_and_layout": True,
            "quality_blocklist_size": len(blocklist),
            "require_variable": True,
            "reject_decimal_or_comma": True,
            "reject_ellipsis": True,
            "reject_prose_run_ge_5": True,
            "reject_incomplete_integral": True,
            "reject_relation_in_script": True,
        },
        "category_stats": category_stats,
        "rejected": rejected,
        "members": [
            {"member": member, "range": [(member - 1) * PER_MEMBER + 1, member * PER_MEMBER], "count": PER_MEMBER}
            for member in range(1, MEMBERS + 1)
        ],
        "categories": CATEGORY_NAMES,
        "quality_blocklist": blocklist_payload + manual_payload,
        "formulas": formulas,
        "manifest_sha256": None,
    }
    payload["manifest_sha256"] = sha256(
        json.dumps(payload["formulas"], ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# CogniVerse 210 条 test-only 公式清单",
        "",
        "本清单用于 **补充实拍测试**。它从 CROHME 官方 test2014/2016/2019 的标签中抽取，",
        "并显式排除：",
        "",
        "- 同伴 adapter 的 train / val / dev_prompt 标签；",
        "- 本仓库 Phase 1 的 train / val 标签；",
        "- 多行/矩阵结构（`\\begin`、`\\end`、`matrix`、`cases`、`array`、`aligned`、"
        "`multline`、`substack`、`\\\\`、`\\cr` 等）；",
        "- 超出 BTTR 词表的 token；",
        "- 解析失败、少于 6 或多于 35 token 的公式；",
        "- 490 条清单的质量 blocklist，以及本次人工复核标记的官方 test 异常标签。",
        "",
        "每条公式按结构 shape 去重，7 位成员每人 30 条，7 个类别各 30 条。",
        "**本清单仅用于测试，禁止用于训练、prompt/阈值选择、checkpoint 选择或预处理调参。**",
        "",
        "## 分工与文件命名",
        "",
        "| 组员 | 编号范围 | 数量 | 压缩包建议 |",
        "| --- | --- | ---: | --- |",
    ]
    for member in range(1, MEMBERS + 1):
        start = (member - 1) * PER_MEMBER + 1
        lines.append(f"| 组员 {member} | {start}–{start + PER_MEMBER - 1} | {PER_MEMBER} | `member{member}.zip` |")
    lines += [
        "",
        "全局文件名为 `1.png` … `210.png`，必须与公式编号一致；每人 30 张。",
        "",
        "## 拍摄要求",
        "",
        "- 白纸、黑笔；不要用红笔、荧光笔或铅笔。",
        "- 一张照片只写一条公式；不要把题号写进照片。",
        "- 公式完整入镜，四周留少量白边；正面拍摄，光线均匀，避免手影、反光和明显透视。",
        "- 按清单 LaTeX 原样书写，保留分式、上下标、根号、积分上下限；不要自行化简或改题。",
        "- 每人 30 张打成一个 zip，内部文件名保持全局编号。",
        "",
        "## 与当前 490 条 photo_test 的关系",
        "",
        "本清单是 **独立的补充测试**，不修改 `data/manifests/photo_test.jsonl`，",
        "也不替换当前 490 条结果。它的公式来自官方 test 标签且排除了 adapter/本仓库",
        "训练池，因此适合回答“未见公式上的照片识别”。但它与 E1 官方 test 共享公式",
        "标签分布，不能声称与 E1 完全独立；同样不能在它上面调参。",
        "",
        "## 公式清单",
        "",
        "以下每条使用 `$$ ... $$` 公式块；请用支持 LaTeX 数学的 Markdown 预览，",
        "或直接打开 [photo_test_testonly_210.pdf](photo_test_testonly_210.pdf) /",
        "[photo_test_testonly_210.html](photo_test_testonly_210.html)。",
        "",
    ]
    for member in range(1, MEMBERS + 1):
        start = (member - 1) * PER_MEMBER + 1
        lines += [f"### 组员 {member}（编号 {start}–{start + PER_MEMBER - 1}）", ""]
        for row in formulas[(member - 1) * PER_MEMBER: member * PER_MEMBER]:
            tags = " / ".join(row["tags"]) or "plain"
            lines += [
                f"**{row['number']}.** {row['category']}（{tags}）· 来源 {', '.join(row['source_splits'])}",
                "",
                "$$",
                row["latex"],
                "$$",
                "",
            ]
        lines.append("")
    lines += [
        "## 质量与计数",
        "",
        f"- 公式总数：{len(formulas)}",
        f"- 结构 shape 数：{len({row['shape'] for row in formulas})}",
        f"- 成员计数：{dict(Counter(row['member'] for row in formulas))}",
        f"- 类别计数：{ {CATEGORY_NAMES[k]: sum(1 for row in formulas if row['category_key'] == k) for k in CATEGORIES} }",
        f"- JSON：`data/photo_test/testonly_210/formulas.json`",
        "",
        "生成命令：`PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/generate_photo_test_210_testonly.py`。",
        "",
    ]
    MD_OUT.write_text("\n".join(lines), encoding="utf-8")

    print(
        json.dumps(
            {
                "formulas": len(formulas),
                "shapes": len({row["shape"] for row in formulas}),
                "members": dict(Counter(row["member"] for row in formulas)),
                "categories": {
                    CATEGORY_NAMES[k]: sum(1 for row in formulas if row["category_key"] == k)
                    for k in CATEGORIES
                },
                "rejected": rejected,
                "category_stats": category_stats,
                "json": str(JSON_OUT),
                "markdown": str(MD_OUT),
                "content_sha256": payload["manifest_sha256"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
