#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v latexmk >/dev/null 2>&1 || ! command -v xelatex >/dev/null 2>&1; then
  echo "需要 XeLaTeX 与 latexmk；请先安装 TeX Live 的 xelatex、latexmk 和 ctex/booktabs/gbt7714 宏包。" >&2
  exit 1
fi
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
cp -f main.pdf "../CogniVerse_技术报告.pdf"
echo "已生成 ../CogniVerse_技术报告.pdf"
