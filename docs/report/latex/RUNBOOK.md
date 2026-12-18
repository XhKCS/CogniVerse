# CogniVerse 技术报告 LaTeX 手动编译 Runbook

本 Runbook 说明如何在本地或课程服务器上从源码手动编译技术报告。报告源码位于 `docs/report/latex/`，最终 PDF 输出到 `docs/report/latex/main.pdf`，并复制为 `docs/report/CogniVerse_技术报告.pdf`。

## 1. 环境要求

需要以下工具：

- **XeLaTeX**（TeX Live 2022 或更新版本）
- **latexmk**（自动调用 XeLaTeX、BibTeX 并处理交叉引用）
- 中文字体：文档使用 `ctexrep` 的 `fontset=fandol`，随 TeX Live 提供 Fandol 字体
- 宏包：`ctex`、`booktabs`、`tabularx`、`array`、`multirow`、`makecell`、`threeparttable`、`longtable`、`tikz`、`pgf`、`caption`、`subcaption`、`float`、`xcolor`、`setspace`、`microtype`、`seqsplit`、`listings`、`hyperref`、`cleveref`、`gbt7714` 等
- 文后参考文献：`refs.bib` 与 `gbt7714-numerical` 样式

Ubuntu/Debian 可参考安装命令（只需执行一次，若已有 TeX Live 可跳过）：

```bash
sudo apt-get update
sudo apt-get install -y \
  latexmk texlive-xetex texlive-lang-chinese texlive-latex-extra \
  texlive-science texlive-pictures texlive-fonts-recommended texlive-bibtex-extra
```

确认工具可用：

```bash
xelatex --version
latexmk --version
```

## 2. 手动编译（最短路径）

在仓库根目录执行：

```bash
cd docs/report/latex
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```

第一次编译会依次运行 XeLaTeX、BibTeX 和必要的交叉引用重跑，耗时约 30–90 秒。成功后生成：

- `docs/report/latex/main.pdf`

将 PDF 同步为交付副本（回到仓库根目录执行）：

```bash
cd ../..
cp -f docs/report/latex/main.pdf docs/report/CogniVerse_技术报告.pdf
```

也可直接使用仓库提供的脚本（等价于编译并复制）：

在仓库根目录运行构建脚本：

```bash
docs/report/latex/build.sh
```

或在 `docs/report/latex/` 内运行：

```bash
./build.sh
```

## 3. 分步命令（手动排查时使用）

若 `latexmk` 因缓存或引用问题失败，可按以下顺序手动执行：

```bash
cd docs/report/latex

# 1) 首次生成 aux/toc/out 与 PDF
xelatex -interaction=nonstopmode -halt-on-error main.tex

# 2) 生成参考文献（GB/T 7714 样式）
bibtex main

# 3) 重新解析参考文献与目录、交叉引用
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
```

确认退出码为 0 后复制：

```bash
cp -f main.pdf ../CogniVerse_技术报告.pdf
```

## 4. 编译后检查

在 `docs/report/latex/` 中检查页数、纸张尺寸和日志：

```bash
pdfinfo main.pdf | grep -E 'Pages|Page size'
grep -nE 'Overfull|Undefined|undefined|multiply defined|Missing' main.log || true
```

- 纸张应为 A4（595.28 × 841.89 pt）。
- `main.log` 不应出现 `Overfull \hbox`、未定义引用（`undefined`）或重复标签（`multiply defined`）。
- 摘要、目录、章节编号、图表编号、参考文献与附录 D（小组分工）应完整；当前版本约 64 页。
- 若修改了图片或图表，重新编译后检查图片清晰度、图注与页面宽度（避免表格/图片超出版心）。

## 5. 重新生成报告图表（可选）

报告中的实验图来自冻结结果，通常无需重新生成。若需重新生成：

```bash
# 在仓库根目录执行
MPLCONFIGDIR=.cache/matplotlib envs/cv-eval/.venv/bin/python \
  scripts/make_report_figures.py
envs/cv-eval/.venv/bin/python scripts/crop_report_web_figures.py
```

Web 截图原始文件位于 `reports/phase6/`，裁剪脚本 `scripts/crop_report_web_figures.py` 会输出到 `docs/report/latex/figures/`。图表生成后再按第 2 节重新编译。

## 6. 清理辅助文件

保留 `main.pdf`、`main.bbl`、`main.xdv`（项目版本记录需要）时可手动删除：

```bash
cd docs/report/latex
rm -f main.aux main.blg main.fdb_latexmk main.fls main.log main.out main.toc
```

也可用 `latexmk -c` 清理中间文件；清理后重新编译会重新生成这些文件。

## 7. 常见问题

| 问题 | 处理 |
| --- | --- |
| `xelatex: command not found` / `latexmk: command not found` | 安装 TeX Live 的 XeLaTeX 与 latexmk，并确认 `PATH` |
| `Font ... not found` | 确认使用 `fontset=fandol` 且安装了 `texlive-lang-chinese` / Fandol 字体 |
| `gbt7714.sty not found` | 安装 `texlive-bibtex-extra` 或含 `gbt7714` 的 TeX Live 宏包 |
| 参考文献显示 `[?]` | 删除 `main.aux`、`main.bbl`、`main.fdb_latexmk` 后重新运行第 2 节命令 |
| `Overfull \hbox` | 检查对应表格/长路径/图片宽度，调整 `\tabcolsep`、列宽、`\path` 或图片宽度后重编译 |
| 中文乱码或方框 | 必须使用 **XeLaTeX**，不要用 pdfLaTeX；确认 `main.tex` 首行 `% !TeX program = xelatex` |
| 需要从干净状态重建 | 删除第 6 节列出的辅助文件后重新执行第 2 节 |

## 8. 一次完整检查命令汇总

```bash
cd docs/report/latex
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
cp -f main.pdf ../CogniVerse_技术报告.pdf
pdfinfo ../CogniVerse_技术报告.pdf | grep -E 'Pages|Page size'
grep -nE 'Overfull|undefined|Undefined|multiply defined|Missing' main.log || true
sha256sum main.pdf ../CogniVerse_技术报告.pdf
```
