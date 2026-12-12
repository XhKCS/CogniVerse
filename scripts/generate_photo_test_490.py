#!/usr/bin/env python3
"""Sample 490 structurally diverse formulas from the official CROHME train set.

The earlier template-generated list had too many near-neighbours (x+1, x+2, ...).
This version samples real CROHME train labels and collapses formulas whose
tokens differ only by variable names / digits into one structural shape, then
picks one representative per shape.  The result is still single-line and inside
the frozen BTTR vocabulary.

Outputs:
  data/photo_test/formulas_490.json
  docs/photo_test_490.md
"""

from __future__ import annotations

import json
import random
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from cogniverse.common.latex import analyze_latex, structure

ROOT = Path(__file__).resolve().parents[1]
TRAIN = ROOT / "data" / "manifests" / "train.jsonl"
JSON_OUT = ROOT / "data" / "photo_test" / "formulas_490.json"
MD_OUT = ROOT / "docs" / "photo_test_490.md"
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
PER_MEMBER = 70
SEED = 42
BLOCKED_INFO = {
    # CROHME train labels that are clearly misleading as stand-alone formulas.
    # The source dataset is not a proof of mathematical correctness.
    "\\gamma^{5}=\\gamma^{0}\\gamma^{1}\\gamma^{2}\\gamma^{3}": {
        "reason": "gamma5 normally needs an i factor; misleading without context",
        "source_sample_id": "crohme_officialtrain_formulaire031-equation043",
    },
    "\\frac{\\sqrt{1+\\cos^{2}(\\theta)}}{2}=\\cos(2\\theta)": {
        "reason": "not a general identity",
        "source_sample_id": "crohme_officialtrain_2009213-137-66",
    },
    "\\cos(\\theta)=\\frac{1-2}{1+2}=-\\frac{1}{3}": {
        "reason": "right-hand side is constant; misleading as a stand-alone formula",
        "source_sample_id": "crohme_officialtrain_formulaire029-equation053",
    },
    "\\sum_{i=0}^{n}ni=2^{n}": {
        "reason": "false for general n",
        "source_sample_id": "crohme_officialtrain_MfrDB3057",
    },
    "(1+x)^{n}=\\sum_{k=0}^{\\infty}nkx^{k}": {
        "reason": "false binomial-series identity",
        "source_sample_id": "crohme_officialtrain_MfrDB3378",
    },
}
BLOCKLIST = set(BLOCKED_INFO)
GREEK = {
    "\\alpha", "\\beta", "\\gamma", "\\delta", "\\Delta", "\\theta",
    "\\lambda", "\\mu", "\\phi", "\\sigma", "\\pi",
}


def has_variable(tokens: tuple[str, ...]) -> bool:
    return any(re.fullmatch(r"[A-Za-z]", token) or token in GREEK for token in tokens)


def has_relation(latex: str) -> bool:
    """True only for a top-level relation, not an '=' inside a subscript."""
    depth = 0
    for token in analyze_latex(latex).tokens:
        if token == "{":
            depth += 1
        elif token == "}":
            depth = max(0, depth - 1)
        elif depth == 0 and token in {"=", "<", ">", "\\leq", "\\geq", "\\neq"}:
            return True
    return False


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


def vocab() -> set[str]:
    path = ROOT / "third_party" / "BTTR" / "bttr" / "datamodule" / "dictionary.txt"
    return {line.strip() for line in path.read_text().splitlines() if line.strip()}


def load_candidates() -> list[dict]:
    vocabulary = vocab()
    by_target: dict[str, dict] = {}
    for line in TRAIN.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        target = row["latex_target"]
        if target in by_target or target in BLOCKLIST:
            continue
        analysis = analyze_latex(target)
        if analysis.error or not (6 <= len(analysis.tokens) <= 35):
            continue
        if any(
            marker in target
            for marker in ("\\begin", "\\end", "\\left", "\\right", "\\ln", "\\\\")
        ):
            continue
        # Readability filters: no decimals/commas, no nonstandard function
        # abbreviations, no naked bracket wrappers, and at least one variable.
        if "." in target or "," in target:
            continue
        if any(
            name in target
            for name in ("tg", "ctg", "erf", "arc", "sinh", "cosh", "tanh")
        ):
            continue
        if "\\sqrt{[" in target:
            continue
        if "\\cdots" in target or "\\ldots" in target:
            continue
        if not has_variable(analysis.tokens):
            continue
        if analysis.tokens and (analysis.tokens[0] == "[" or analysis.tokens[-1] == "]"):
            continue
        if analysis.tokens and analysis.tokens[0] == "(" and analysis.tokens[-1] == ")":
            continue
        without_macros = re.sub(r"\\[A-Za-z]+", "", target)
        if re.search(r"[A-Z][a-z]", without_macros):
            continue
        if set(analysis.tokens) - vocabulary:
            continue
        by_target[target] = {
            "latex": target,
            "tokens": analysis.tokens,
            "tags": structure(analysis.tokens),
            "source_sample_id": row["sample_id"],
        }
    return list(by_target.values())


def main() -> None:
    candidates = load_candidates()
    # One representative per structural shape.  Prefer a medium-length example
    # so the list is neither trivial nor extremely long.
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in candidates:
        groups[shape(row["tokens"])].append(row)
    representatives: list[dict] = []
    for rows in groups.values():
        representatives.append(
            min(
                rows,
                key=lambda row: (
                    not has_relation(row["latex"]),
                    abs(len(row["tokens"]) - 18),
                    len(row["latex"]),
                    row["latex"],
                ),
            )
        )

    by_category: dict[str, list[dict]] = defaultdict(list)
    for row in representatives:
        by_category[category(row["tags"])].append(row)
    rng = random.Random(SEED)
    selected: dict[str, list[dict]] = {}
    for key in CATEGORY_NAMES:
        rows = by_category[key]
        # Root expressions are naturally equation-free.  Other categories prefer
        # a top-level relation, but a few (e.g. bare summation identities) do not
        # have one; fill the remaining slots with the best non-relation shapes.
        if key != "B":
            related = [row for row in rows if has_relation(row["latex"])]
            if len(related) >= 70:
                rows = related
            else:
                extras = sorted(
                    (row for row in rows if not has_relation(row["latex"])),
                    key=lambda row: (abs(len(row["tokens"]) - 18), len(row["latex"]), row["latex"]),
                )
                rows = related + extras[: 70 - len(related)]
        if len(rows) < 70:
            raise ValueError(f"category {key} has only {len(rows)} usable shapes")
        rows = sorted(rows, key=lambda row: (len(row["tokens"]), row["latex"]))
        indices = [round(index * (len(rows) - 1) / 69) for index in range(70)]
        picked = [rows[index] for index in indices]
        rng.shuffle(picked)
        selected[key] = picked

    formulas = []
    number = 1
    for member in range(1, MEMBERS + 1):
        for slot in range(10):
            for key in CATEGORY_NAMES:
                row = selected[key][(member - 1) * 10 + slot]
                formulas.append(
                    {
                        "number": number,
                        "member": member,
                        "category": CATEGORY_NAMES[key],
                        "latex": row["latex"],
                        "tags": row["tags"],
                        "filename": f"{number}.png",
                        "source_sample_id": row["source_sample_id"],
                        "shape": shape(row["tokens"]),
                    }
                )
                number += 1
    if number != 491 or len({row["shape"] for row in formulas}) != 490:
        raise ValueError("Expected 490 globally distinct structural shapes")

    payload = {
        "schema": "cogniverse-photo-test-490-v1",
        "created_at": datetime.now(UTC).isoformat(),
        "description": "490 条从 CROHME 官方训练集抽取的单行公式；按结构形状去重，7 名组员各 70 条。",
        "source": {
            "split": "crohme_officialtrain",
            "selection": "unique latex_target, 6-40 tokens, BTTR vocabulary, one representative per alphanumeric-shape",
            "official_test_used": False,
        },
        "members": [
            {"member": member, "range": [(member - 1) * 70 + 1, member * 70], "count": 70}
            for member in range(1, MEMBERS + 1)
        ],
        "categories": CATEGORY_NAMES,
        "quality_blocklist": [
            {"latex": latex, **info} for latex, info in BLOCKED_INFO.items()
        ],
        "formulas": formulas,
    }
    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# CogniVerse photo_test 490 条公式清单",
        "",
        "本文件用于组内 7 名成员分头手写实拍。**每条公式拍一张照片，文件名必须使用公式编号**，例如第 47 条保存为 `47.png`。",
        "",
        "公式来自 **CROHME 官方训练集** 的真实标签，按结构形状去重（变量名/数字归一化），",
        "没有使用官方 test 图片或标签；真实手写照片独立采集。",
        "CROHME 标签不保证数学上完全正确；已人工剔除 5 条明显误导/错误的标签，",
        "见 `data/photo_test/formulas_490.json` 的 `quality_blocklist`。",
        "",
        "## 分工",
        "",
        "| 组员 | 编号范围 | 数量 | 压缩包建议 |",
        "| --- | --- | ---: | --- |",
    ]
    for member in range(1, MEMBERS + 1):
        start = (member - 1) * 70 + 1
        lines.append(f"| 组员 {member} | {start}–{start + 69} | 70 | `member{member}.zip` |")
    lines += [
        "",
        "## 拍摄要求",
        "",
        "- 白纸、黑笔；不要用红笔、荧光笔或铅笔。",
        "- 一张照片只写一条公式；不要把题号写在照片里；照片文件名就是题号。",
        "- 公式完整入镜，四周留少量白边；正面拍摄，光线均匀，避免手影、反光和明显透视。",
        "- 保留上下标、分式、根号、积分上下限等结构；按清单的 LaTeX 写，不要自行化简或改题。",
        "- 支持 PNG/JPEG/WebP；每人把 70 张图片打成一个 zip，文件名保持 `1.png` … `490.png`。",
        "",
        "## 关于多行/矩阵",
        "",
        "本清单 490 条全部为**单行公式**，与 CROHME/BTTR 训练标签一致。检查原始训练集：",
        "`matrix` 标签为 0，`\\begin`/`cases`/`\\\\`/`\\cr` 均为 0；BTTR 词表也没有",
        "`\\begin`、`\\end`、`matrix`、`cases` 等 token。因此主 photo_test 不加入多行公式；",
        "多行/矩阵只建议作为单独的诊断附录，不混入主指标（见实验发现文档）。",
        "",
        "## 公式清单",
        "",
        "以下每条公式使用 `$$ ... $$` 公式块；请使用支持 LaTeX 数学的 Markdown 预览",
        "（VSCode 内置预览、GitHub、Typora 等），或直接打开 [photo_test_490.pdf](photo_test_490.pdf)。",
        "",
    ]
    for member in range(1, MEMBERS + 1):
        start = (member - 1) * 70 + 1
        lines += [f"### 组员 {member}（编号 {start}–{start + 69}）", ""]
        for row in formulas[(member - 1) * 70: member * 70]:
            tags = " / ".join(row["tags"]) or "plain"
            lines += [
                f"**{row['number']}.** {row['category']}（{tags}）",
                "",
                "$$",
                row["latex"],
                "$$",
                "",
            ]
        lines.append("")
    lines += [
        "## 交付",
        "",
        "每个组员交一个 zip：`member1.zip` … `member7.zip`，内部文件名为 `1.png` … `490.png`。",
        "收齐后把所有图片放到服务器同一个目录，再按编号导入并生成 `photo_test` manifest。",
        "",
        "服务器导入命令（项目根目录执行；可重复 `--zip`）：",
        "",
        "```bash",
        "PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/import_photo_test_490.py \\",
        "  --zip member1.zip --zip member2.zip --zip member3.zip --zip member4.zip \\",
        "  --zip member5.zip --zip member6.zip --zip member7.zip",
        "```",
        "",
        "脚本会校验 1–490 每号恰好一张图，生成 `data/manifests/photo_test.jsonl`、",
        "`data/photo_test/fingerprint.json` 和 `data/processed/images/photo_test/`；",
        "不会改动 CROHME 主 fingerprint。导入后运行 `CONFIRM=E2 scripts/run_phase5_e2.sh`。",
        "",
    ]
    MD_OUT.write_text("\n".join(lines), encoding="utf-8")
    print(
        json.dumps(
            {
                "formulas": len(formulas),
                "shapes": len({row["shape"] for row in formulas}),
                "categories": {
                    name: sum(1 for row in formulas if row["category"] == name)
                    for name in CATEGORY_NAMES.values()
                },
                "members": {
                    member: sum(1 for row in formulas if row["member"] == member)
                    for member in range(1, MEMBERS + 1)
                },
                "json": str(JSON_OUT),
                "markdown": str(MD_OUT),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
