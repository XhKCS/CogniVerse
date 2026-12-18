# CogniVerse 技术报告 LaTeX 源码

本目录是技术报告的完整 LaTeX 源码，使用 **XeLaTeX + latexmk** 编译，PDF 直接由 LaTeX 排版生成，不使用 HTML/Chromium 打印。

## 目录结构

```text
docs/report/latex/
├── main.tex                 # 主文件：封面、样式、章节顺序、参考文献
├── refs.bib                 # GB/T 7714 参考文献数据库
├── sections/                # 分章节正文源码
│   ├── 01_introduction.tex
│   ├── 02_related_work.tex
│   ├── 03_methods.tex
│   ├── 04_data_protocol.tex
│   ├── 05_results.tex
│   ├── 06_system.tex
│   ├── 07_discussion.tex
│   ├── 08_conclusion.tex
│   └── 09_appendix.tex
├── figures/                 # 由冻结实验结果生成的矢量图与截图
├── assets/buaa_logo.png     # 学校 logo
├── build.sh                 # 一键编译并复制 PDF
└── README.md
```

## 编译

```bash
cd docs/report/latex
./build.sh
```

等价命令：

```bash
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```

编译需要 XeLaTeX、latexmk、ctex、booktabs、tabularx、tikz、gbt7714 等 TeX Live 宏包，以及 Fandol 中文字体。编译完成后 `main.pdf` 为 A4 报告，`build.sh` 会将其复制为 `docs/report/CogniVerse_技术报告.pdf`。

## 重新生成图表

报告中的实验图由冻结结果重新绘制，不重新推理、不改动实验结果。在项目根目录运行：

```bash
MPLCONFIGDIR=.cache/matplotlib \
  envs/cv-eval/.venv/bin/python scripts/make_report_figures.py
```

脚本读取 `results/summary/`（含 V2 分析 `report_v2_analysis.json` 与 E4 分析 `e4_25_results.json`）、`results/runs/`、`checkpoints/` 与 `data/manifests/`，输出 PDF/PNG 到 `figures/`。Web 截图来自本地运行的真实工作台，并由 `scripts/crop_report_web_figures.py` 裁剪到关键区域；`fig_e5_examples.png` 中的图像来自 `data/e5/` 的冻结退化图像。

## 手动编译 Runbook

详细的依赖安装、手动编译、分步排查、清理与检查命令见 [RUNBOOK.md](RUNBOOK.md)。
