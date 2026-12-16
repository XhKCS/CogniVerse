# Phase 6｜Web 应用、Markdown 笔记与多区域裁剪

日期 2026-12-01（Asia/Shanghai）。范围：FastAPI + SQLite 后端、独立模型 worker、React + TypeScript + Vite + KaTeX 前端、Markdown 笔记、多区域裁剪识别、真实模型联调、SSH 端口转发 runbook。本阶段当时只接入 **BTTR 基线** 与 **Qwen3-VL-4B-Instruct 零样本**；Phase 4 后已把同伴 LoRA adapter 作为第三个 worker 接入；2026-12-07 又把同伴 BTTR seed7 作为第四个 worker 接入，见 [Phase 4 进度](phase4.md)、[BTTR seed7](bttr_seed7.md) 与相关 ADR。

本轮在初版 Web 工作台上增加了两项需求：

1. 上传图片后可框选多个区域，每个区域单独裁剪、上传、识别；
2. 笔记本身是真正的 Markdown 笔记软件，支持任意正文、预览、导出；“插入”提供公式块、上传图片识别、图片、表格和代码块（8 种显式语言 + 默认自动高亮）。

## 1. 实现

### 后端

- `db.py`：schema v2。`notes.content_md` 保存 Markdown 正文；旧 v1 数据库自动加列，并把 `note_items` 回填为 `$$...$$` 块。迁移只在 `user_version < 2` 时执行。
- `repository.py`：笔记创建/更新支持 `content_md`；列表返回 `preview`、`item_count`；旧条目 API 仍会把公式追加到正文。
- `schemas.py`：`NoteCreate.content_md`、`NoteUpdate(name?, content_md?)`；正文上限 200,000 字符。
- `export.py`：Markdown 导出正文原文 + 元数据注释；TeX 导出对 Markdown 子集做 best-effort 转换（标题、段落、列表、引用、代码、行内/块公式、粗体/斜体/链接），转义 `% & # _ { }` 等。
- `main.py`：`PATCH /notes/{id}` 支持改名/改正文；导出以正文为准；空笔记 409。
- `storage.py` / `jobs.py` / `workers.py`：沿用初版；图片校验、串行队列、部分失败、重启恢复不变。

### 模型 worker

`src/cogniverse/workers/model_worker.py` 在模型自己的 uv 环境运行，只监听 `127.0.0.1`，只接受启动参数固定的模型；单飞锁，忙时 503；`/health` 返回真实 `loading/ready/error`、revision、busy、device。

### 前端

- React 19.3.1 + TypeScript 5.9.3 + Vite 8.4.0 + KaTeX 0.19.1 + `marked` 18.4.0 + `dompurify` 3.5.0 + `highlight.js` 11.12.0。
- **笔记**：左侧笔记列表（搜索、新建、删除）；中间 Markdown 编辑器（编辑/分栏/预览，预览与编辑同宽）；标题、字符数、自动保存 1.2 s、Ctrl+S、未保存提示；`插入 ▾` 菜单。
- **插入菜单**：公式（插入公式块 / 上传图片识别）、内容（插入图片 / 插入表格 / 插入代码块）。表格通过弹框选择行数/列数（行数含表头）；代码块语言第一项为“默认（自动高亮）”，另有 Java、Python、C、C++、JavaScript、TypeScript、JSON、bash；预览使用 highlight.js 高亮。
- **Markdown 渲染**：标题、段落、列表、表格、引用、代码块、粗体/斜体/行内代码、链接、本机上传图片、`$...$` / `$$...$$` / `\(...\)` / `\[...\]` 公式。`marked` 输出经 DOMPurify 清洗；KaTeX `trust=false`；只允许 `/api/v1/images/` 或 data:image 图片，外部图片与 script/iframe 被移除；代码块用 highlight.js 高亮。
- **多区域裁剪**：`CropSelector` 在图片上拖拽多个矩形；归一化坐标；Canvas 裁剪成白底 PNG；每个区域依次上传、识别；“全图”“清空框选”“删除区域”。
- **裁剪缩放/拖动**：裁剪区工具栏支持 `50%–400%` 缩放、复位、`框选`/`拖动` 模式切换；缩放保持视口中心；放大后可拖动画布查看细节，框选坐标仍是相对原图的归一化坐标。
- **BTTR 照片预处理**：我方 Web worker 使用 `configs/bttr_web.yaml` 的 `binarize: auto`；照片类非二值图先做背景归一化 + Otsu，再转成 BTTR 的黑底白字；过宽照片再加 `max_width=450` 上限。canonical CROHME 二值图走原路径、不缩放，离线 Phase 2 评测仍用 `binarize: false`，历史指标不受影响。实现见 `src/cogniverse/models/bttr_preprocess.py`。
- **同伴 BTTR seed7**：`bttr_seed7` 使用同伴 checkpoint 和 `preprocess: partner`（边缘极性、单行高 100、全局 Otsu），端口 8014；与我方 BTTR 并列，供 Web 实拍对照。
- **图片上传反馈**：插入图片时编辑器顶部显示“正在上传图片…”，预览区显示带转圈的空图片占位；完成后替换为真实图片。
- **结果插入**：每个模型结果有“复制”“插入到笔记”；插入位置为编辑器最后光标/选区；插入后自动保存。
- **失败隔离**：某区域或某模型失败只影响自己的卡片；`partial_failed` 明确显示。

### 启动/测试脚本

- `scripts/build_web.sh`、`scripts/start_demo.sh`、`scripts/stop_demo.sh`：生产构建、启动/停止三进程。
- `scripts/check_web_e2e.py`：标准库 API E2E（上传→识别→笔记→导出）。
- `scripts/check_web_multicrop.cjs`：Playwright 真实多区域裁剪 + Markdown 笔记 + 插入 + 导出 + 刷新持久化。
- `scripts/check_web_markdown.cjs`：Playwright 任意 Markdown/表格/代码/公式/XSS 清洗测试。
- `scripts/check_web_insert.cjs`：插入菜单两项的真实浏览器测试。
- `scripts/check_web_crop_zoom.cjs`：裁剪区缩放/拖动/框选坐标不变性的真实浏览器测试。
- `scripts/screenshot_web.cjs`：单图识别、复制、插入、保存、截图。

## 2. 真实运行状态

| 项目 | 实际值 |
| --- | --- |
| 服务器 | `cxh@ubuntu`，项目根 `/data/cxh/.../CogniVerse` |
| GPU | `GPU_ID=0`；GPU 1 的其他用户进程未触碰 |
| 应用端口 | `127.0.0.1:8100`（服务器 `8000` 已被其他用户服务占用，未终止） |
| worker 端口 | `127.0.0.1:8011`（BTTR）、`8012`（Qwen） |
| BTTR | `best-025-006786.ckpt`，SHA `ef8987de…`，status ready |
| Qwen | revision `ebb281ec…`，status ready |
| 双模型常驻显存 | 启动后 GPU 0 约 9.3–9.6 GiB |
| 前端 | `app/frontend/dist`，由 FastAPI `/` 托管，200 `text/html` |
| 日志 | `reports/phase6/{api,bttr-worker,vlm-worker}.log` |
| 旧笔记迁移 | 6 篇旧笔记全部回填 `content_md`，重启后仍可读 |

## 3. 真实联调证据（不是 mock）

### 3.1 10 次连续单用户请求

命令：

```bash
python3 scripts/check_web_e2e.py --base-url http://127.0.0.1:8100 \
  --image data/processed/images/val/crohme_officialtrain_101_edwin.png \
  --models bttr qwen3vl_zero --repeats 10 \
  --output reports/phase6/e2e-10.json --note
```

退出码 0；10/10 `completed`，每个 job 两个模型均 `ok`。

| 模型 | 成功 | 时延 median | 最小 | 最大 |
| --- | ---: | ---: | ---: | ---: |
| BTTR | 10/10 | 367.2 ms | 352.7 ms | 393.9 ms |
| Qwen3VL zero | 10/10 | 1,509.2 ms | 1,490.3 ms | 1,556.6 ms |

job 墙钟 median 3,900.4 ms。输出：

- BTTR：`S=(\sum_{i=1}^{n}\theta_{i}-(n-2)\pi)r^{2}`
- Qwen：`S=\left(\sum_{i=1}^{n}\theta_{i}-(n-2)\pi\right)r^{2}`

笔记保存 2 条，导出 `reports/phase6/phase6-note.md` 与 `.tex`；退出码 0。

### 3.2 部分失败

停掉 VLM worker（只 kill 自己的 PID）后提交同一图片的两个模型：

- job `partial_failed`；
- BTTR `ok`，1,212.9 ms；
- Qwen `error / MODEL_UNAVAILABLE`；
- 证据 `reports/phase6/partial-failure.json`。

随后 `scripts/stop_demo.sh` + `scripts/start_demo.sh` 恢复双模型 ready。没有伪造 Qwen 结果，也没有静默 fallback。

### 3.3 重启持久化

- 旧版：完整停止/重启 demo 前后 `/api/v1/notes` 的 ID 集合与条目数一致（3 篇，1/2/2 条），证据 `notes-before-restart.json`、`notes-after-restart.json`。
- 新版：多区域测试笔记保存后刷新页面，标题、正文和 3 个公式块全部恢复；`multicrop-result.json` 的 `persisted = {title:true, text:true, blocks:3}`。
- 数据库迁移后旧笔记的 `content_md` 回填成功，重启不重复覆盖用户后来清空的正文。

### 3.4 笔记 CRUD / 导出

真实 API 顺序测试：创建 → 手动加公式 → 重命名 → 名称搜索 → 修改 LaTeX/顺序 → 导出 md/tex → 删除条目 → 删除笔记，全部成功；证据 `reports/phase6/notes-crud.json`。

新版额外测试：

- 创建带 `content_md` 的笔记 → PATCH 任意 Markdown → `.md` 导出保留正文（含 `50%`）→ `.tex` 输出 `\subsection*` 与 `50\%` → 清空正文后导出返回 409。
- v1 数据库迁移测试：旧 `note_items` 两行回填为两个 `$$` 块，`item_count=2`。

### 3.5 上传/安全

- PNG、JPEG、WebP 均被重新编码为 PNG 并返回正确尺寸；
- 伪造图片 422；GIF 415；超过 10 MB 413（API 测试）；
- 未被引用的图片可删除；引用中的图片删除 409；
- 响应头含 `X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、`Cache-Control: no-store`；
- CORS 只回显 `http://127.0.0.1:8100`；
- Markdown 预览中的 `<script>` 不执行：`script=0`、`window.__xss=false`。

### 3.6 多区域裁剪识别

测试图 `reports/phase6/multi-formula-input.png`：把 3 个真实内部 val 公式拼到一张白底图（y^4+y+1=0、T∈E、√9），在浏览器中拖拽 3 个区域。

命令：

```bash
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/check_web_multicrop.cjs
```

结果：

| 区域 | BTTR | Qwen 零样本 |
| --- | --- | --- |
| 1 | `y^{4}+y+1=0` 成功 | `y^{4}+y+1=0` 成功 |
| 2 | `T<E` 成功 | `T\in E` 成功 |
| 3 | `\sqrt{9}` 成功 | `\sqrt{9}` 成功 |

- 3/3 区域完成，两个模型均返回；
- 每个区域单独裁剪、上传、识别；时延约 0.2–0.4 s（BTTR）、1.5 s 级（Qwen）；
- 插入 3 个公式块；Markdown 正文 112 字符；刷新后 3 个块仍在；
- `.md`、`.tex` 均下载成功；复制剪贴板为 `y^{4}+y+1=0`；
- 证据 `reports/phase6/multicrop-result.json`、`multicrop.log`、`multicrop-note.{md,tex}`；
- 截图 `reports/phase6/web-multicrop.png`、`web-multicrop-reload.png`。
- 缩放/拖动浏览器实测：100% → 150% 时图片宽 398 → 597 px；拖动后
  `scrollLeft` 100 → 199；缩小到 50% 时宽 199 px；随后框选仍能生成 1 个区域；
  控制台错误 0。证据 `reports/phase4/crop-zoom-result.json`、截图
  `reports/phase4/web-crop-zoom.png`。
- 在 150% 且已拖动、`scrollLeft=100` 的状态下框选，读取 DOM 归一化矩形并与
  鼠标坐标按 `stage.getBoundingClientRect()` 计算的理论值比较：四个分量最大
  绝对误差 `4.8e-7`，证明缩放/平移没有改变框选坐标语义。证据
  `reports/phase4/crop-zoom-select-result.json`、截图
  `reports/phase4/web-crop-zoom-select.png`。

### 3.7 Markdown 笔记渲染

命令：

```bash
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/check_web_markdown.cjs
```

检查结果：`table=1`、`code=1`、`quote=1`、`bold=1`、`inline_math=2`、`block_math=1`、`script=0`、`xss_flag=false`；导出的 `.md` 保留表格与原始 `<script>` 文本（文本导出，不执行）。证据 `reports/phase6/markdown-result.json`、`markdown-note.md`，截图 `reports/phase6/web-markdown.png`。

### 3.8 插入菜单与内容

命令：

```bash
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/check_web_insert.cjs
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/check_web_content.cjs
```

结果：

- 菜单包含“插入公式块”“上传图片识别公式”“插入图片”“插入表格”“插入代码块”；
- 代码块语言下拉第一项为“默认（自动高亮）”，另有 Java、Python、C、C++、JavaScript、TypeScript、JSON、bash；
- 表格弹框选择 4 行 × 5 列，插入后 Markdown 有 5 条表格行（表头 + 分隔 + 3 数据行）；
- 默认代码块插入成功；图片通过 `/api/v1/images/` 插入并预览；
- 上传延迟测试中，“正在上传图片…”横幅和预览转圈占位可见，完成后消失；
- 8 个显式语言代码块全部生成 `hljs` 和对应 `language-*` 类；另有一块默认围栏代码自动高亮；9/9 均有高亮 span；
- 预览与编辑宽度均为 798 px（相等）；
- 控制台错误 0；证据 `reports/phase6/content-insert-result.json`、`insert-menu-result.json`、`web-table-modal.png`、`web-uploading.png`。

### 3.9 单图截图

`scripts/screenshot_web.cjs` 真实浏览器：上传单图 → 识别整图 → 两个模型成功 → 复制（剪贴板一致）→ 插入到笔记 → 保存 → 截图。截图 `reports/phase6/web-workbench.png`，控制台错误 0。

### 3.10 BTTR 照片二值化

在 16 张内部 val 图上同时测试干净 canonical 和“灰底/渐变/噪声”照片模拟图：

| 预处理 | 干净 exact | 照片模拟 exact |
| --- | ---: | ---: |
| 原灰度 + 反色 | 9/16 | 0/16 |
| 直接 Otsu | 0/16 | 6/16 |
| 背景归一化 + Otsu | 9/16 | 9/16 |

真实上传照片二值化并限制宽度后，输出从完全乱码变为更像公式（如 `(\lambda+h)A=1A+uA`），但仍不正确；同一张图上 Qwen 零样本输出
`(\lambda+\mu)A=\lambda A+\mu A`，LoRA 输出相同（零样本带 `$$` 包裹）。二值化是
合理且必要的预处理，但不能消除手写风格/域偏移；照片场景优先用 VLM。Web 开关为
`binarize: auto`，离线评测保持关闭。证据：`reports/phase4/binarize_probe/eval_result2.json`、
`production_eval.json`、`actual_result.json`、`vlm_actual_photo.json`；决策见
`docs/decisions/010-bttr-binarization.md`，完整审计见
[BTTR 照片审计](bttr_photo_audit.md)。

## 4. 测试

### Mock 边界

`tests/web/test_web_api.py` 用 `FakePool` 测试 API/队列/DB/导出，不接 GPU，不作为交付实测。覆盖上传校验、完成/部分失败/超时、模型不可用、未知模型、笔记持久化、Markdown 导出、危险宏、队列满、v1 迁移。

### 命令与结果

| 命令 | 退出码 | 结果 |
| --- | ---: | --- |
| `PYTHONPATH=src:app/backend envs/cv-web/.venv/bin/python -m pytest -q tests/web tests/unit/test_vlm_config.py` | 0 | 14 passed |
| `CV_NODE=…/node v22.22.1 PYTHONPATH=src envs/cv-eval/.venv/bin/python -m pytest -q` | 0 | 55 passed, 2 skipped（web 测试在无 FastAPI 的 cv-eval 中跳过） |
| `npm --prefix app/frontend test` | 0 | 3 passed（KaTeX） |
| `npm --prefix app/frontend run typecheck` | 0 | 通过 |
| `npm --prefix app/frontend run build` | 0 | 生产构建成功（chunk 592 kB，仅提示） |
| `bash -n scripts/*.sh` | 0 | 语法通过 |
| `python -m compileall` | 0 | 后端/worker/脚本通过 |
| `check_web_multicrop.cjs` | 0 | 3 区域、2 模型、插入/导出/刷新持久化通过 |
| `check_web_markdown.cjs` | 0 | 表格/代码/引用/公式/XSS 清洗通过 |
| `check_web_insert.cjs` | 0 | 插入菜单两项通过 |
| `check_web_content.cjs` | 0 | 图片/表格/代码插入、8 语言高亮、预览满宽通过 |

## 5. SRS FR/NFR 验收

| ID | 状态 | 证据 / 说明 |
| --- | --- | --- |
| FR-01 上传预览/重选 | PASS | 上传 API；多格式；截图；损坏 422 |
| FR-02 裁剪/90°旋转 | **PASS** | 多区域裁剪已实现并真实测试；上传后支持多次顺时针 90° 旋转，框选区域同步变换；浏览器测试 `reports/phase6/web-rotate-result.json` 通过 |
| FR-03 模型列表/状态 | PASS | `/api/v1/models` 真实 ready/loading/unavailable；截图 |
| FR-04 单模型识别 | PASS | 两种模型真实 E2E；raw/latex/render/latency/revision |
| FR-05 对比与部分失败 | PASS | 10/10 对比；真实 VLM 停机的 `partial_failed`；多区域逐模型结果 |
| FR-06 编辑/KaTeX/错误 | PASS | Markdown 编辑 + 实时预览；KaTeX trust=false；截图 |
| FR-07 复制/保存/导出 | PASS | 剪贴板实测；Markdown 正文/图片/表格/代码块保存并刷新恢复；md/tex 下载 |
| FR-08 历史搜索/删除 | PASS | 笔记名称搜索、笔记/条目/图片删除；无按时间筛选（可后续） |
| FR-09 实验看板 | **PARTIAL** | 后端 `/experiments/summary` 读真实 metrics；前端未做独立看板页 |
| FR-10 CLI | PASS | 数据/训练/零样本/评分/Web 启动命令；失败非零退出 |
| FR-11 队列/超时/恢复 | **PARTIAL** | 有界队列 429、超时码、重启恢复；未实现运行中 GPU 任务取消/重试 |
| FR-12 health/models/重启 | PASS | 真实 health；worker 停机 unavailable；重启后笔记保留 |
| NFR-01 可靠性 | PASS | 10/10 完成；部分失败可见；多区域部分失败隔离；无未处理异常 |
| NFR-02 性能 | PASS | BTTR p50 367 ms；Qwen p50 1.51 s；多区域串行仍远低于 30 s/模型目标 |
| NFR-03 易用性 | PASS | 上传→框选→识别→插入→编辑→导出；截图 |
| NFR-04 安全 | PASS | localhost、10 MB/20 MP、实际解码、随机名、参数化 SQL、CORS、KaTeX trust=false、Markdown HTML 清洗、无 shell、错误脱敏 |
| NFR-05 隐私 | PASS | 图片只存 `data/app`；无外部 API；日志不含图片内容；Markdown 外链图片不渲染 |
| NFR-06 可复现 | PASS | revision/checkpoint SHA、配置 hash、run_meta、真实 E2E 日志 |
| NFR-07 可维护 | PASS | 公共 schema/adapter；后端/前端测试；mock 与真实分离；ADR 006 |
| NFR-08 部署 | PASS | `build_web.sh`、`start_demo.sh`、`stop_demo.sh`、runbook、SSH 转发 |

## 6. 产物

| 产物 | 路径 |
| --- | --- |
| 单图截图 | `reports/phase6/web-workbench.png` |
| 多区域截图 | `reports/phase6/web-multicrop.png`、`web-multicrop-reload.png` |
| 裁剪缩放/拖动 | `reports/phase4/crop-zoom-result.json`、`web-crop-zoom.png` |
| BTTR 照片二值化 | `reports/phase4/binarize_probe/`（`production_eval.json`、`actual_result.json`、变体图） |
| 同伴 BTTR seed7 | `checkpoints/bttr/official-seed7/`、`reports/phase4/bttr_seed7_samples/`、`web-four-models.png` |
| 缩放后框选坐标 | `reports/phase4/crop-zoom-select-result.json`、`web-crop-zoom-select.png` |
| Markdown 截图 | `reports/phase6/web-markdown.png` |
| 多区域结果 | `reports/phase6/multicrop-result.json`、`multicrop.log` |
| 多区域导出 | `reports/phase6/multicrop-note.{md,tex}` |
| Markdown 结果 | `reports/phase6/markdown-result.json`、`markdown-note.md` |
| 插入菜单 | `reports/phase6/insert-menu-result.json` |
| 内容插入/高亮 | `reports/phase6/content-insert-result.json`、`content-insert.log` |
| 内容截图 | `reports/phase6/web-content.png` |
| 表格弹框 | `reports/phase6/web-table-modal.png` |
| 上传占位 | `reports/phase6/web-uploading.png` |
| 10 次 E2E | `reports/phase6/e2e-10.json`、`e2e-10.log` |
| 部分失败 | `reports/phase6/partial-failure.json` |
| 重启持久化 | `reports/phase6/notes-{before,after}-restart.json` |
| 启动/停止 | `scripts/start_demo.sh`、`scripts/stop_demo.sh` |
| Runbook | [`docs/runbook.md`](../runbook.md) |
| 架构 ADR | [`docs/decisions/005-web-app-architecture.md`](../decisions/005-web-app-architecture.md) |
| 笔记/裁剪 ADR | [`docs/decisions/006-markdown-notes-and-cropping.md`](../decisions/006-markdown-notes-and-cropping.md) |

## 7. 风险与未完成

- 90° 旋转已实现：上传后可多次顺时针旋转，框选区域同步变换，旧识别结果清空；FR-02 标 PASS。
- 按时间筛选、实验看板前端未完成；FR-08/09 标 PARTIAL。
- 运行中 GPU 任务不能取消；HTTP 超时后 worker 仍可能收尾，后续请求等待锁。课程单用户演示接受。
- Markdown 预览不允许外部图片标签，避免浏览器向第三方发起请求；用户仍可在正文保留图片链接文本。
- 旧 `note_items` 的 PATCH/DELETE 不同步 `content_md`；前端已不使用这些接口，只保留兼容。
- 没有账号/认证，默认只允许 localhost + SSH 转发；不得公网暴露。
- 服务器 8000 被其他用户服务占用，本 demo 使用 8100；未终止他人进程。
- `.tex` 是 Markdown 子集 best-effort；中文需要 XeLaTeX/LuaLaTeX 与 CJK 宏包（如 ctex），`.md` 才是完整正文。
- Phase 6 当时只接入两个模型；Phase 4 后 LoRA worker（8013）和同伴 BTTR seed7（8014）已接入，协议不变。四模型同时常驻约需 19–21 GiB 显存。
- 2026-12-07 追加：顶部三视图（笔记/实验看板/实拍标注）；实验看板读取 `results/runs`、训练日志和 GPU；实拍标注提供 120 条公式、上传/审核/独立 photo_test 导出。FR-09 由部分实现提升为可用页面；仍不提供按时间筛选。
- 应用 DB 是用户数据，不是实验结果来源；实验指标仍以 `results/runs/*` 为准。

## 8. 下一阶段入口

- Phase 4：同伴 adapter 已接入为 `qwen3vl_lora` worker（同一 base snapshot + adapter，端口 8013）；它的 P6 prompt 和训练划分与本仓库不同，只作演示，不能替代本仓库 Phase 4 评测。详见 [Phase 4 进度](phase4.md)。
- Phase 5：用冻结配置跑官方 test 与 `photo_test`，结果写入 `results/runs`，不要从应用 DB 取实验指标。
- Phase 7：报告/PPT 使用 `docs/report/vlm_zero_results.md`、`docs/report/bttr_formal_results_example.md`、本文件、`web_app.md` 与截图。

## 9. 2026-12-12 实验看板详情增强

在原有实验看板基础上新增：

- 点击任意已完成 run 的“详情”，展示单 run 指标、逐例原测试图片、Gold、原始输出、
  规范化预测、status、符号编辑距离和结构标签；
- 可在同 split 的其他模型 run 之间切换（E1 的 test2014/16/19 与 E2 的 photo_test）；
- 支持“仅看错误”、按 tag/writer 筛选、搜索 sample、分页；
- Gold 与预测同时展示渲染公式与 Raw 原文（`latex_raw` / `raw_output`）；Raw 默认折叠、点击展开，用于观察渲染后不明显的空格、外层 `$`、花括号和别名差异；
- 自动汇总 tag/writer 重灾区，并按编辑距离展示典型 bad case；
- 详情使用只读 endpoint，图片通过 manifest 的安全路径解析，不写实验数据；
- `?view=experiments&run=<run_id>` 可直接打开详情。

验证：

- E2 LoRA run：490 样本、80 错误、12 个 bad case；tag/writer 汇总与图片 endpoint 正常；
- E1 LoRA test2019：1,199 样本，按 `nested` 过滤 106 条，分页正常；
- Web API 测试 13 passed；前端 3 passed + build 通过。

## 10. 2026-12-13 E3 复核工作台

新增顶部 **E3 复核** 页（`?view=e3`）：

- 展示 E3 汇总状态、当前 reviewer 的 `已复核/104` 进度、E1/E2 结构/长度/writer 表和 5 张 E3 图；
- 104 条固定 seed 复核样本按子集（E1/E2 错误、E1 跨模型、E2 正确 QA）、状态（未复核/已复核）和搜索筛选；
- 逐例显示原图、Gold、当前模型输出、M1/M2/M3 并排渲染；Raw 默认折叠；
- 表单支持 error types、擅自化简/纠正、上下标附着、分母/根式范围、E2 data issue、备注；
- “保存草稿”/“保存并下一例”/“只保存为已复核”；保存后停在未复核筛选时队列会刷新；
- 右上角导出当前 reviewer 的合并 CSV；
- 复核结果写 `data/app/cogniverse.sqlite3` 的 `e3_reviews` 表（reviewer, review_id 唯一），不覆盖 `reports/phase5/e3_manual_review.csv`；
- 页面显示 reviewer1 单人复核已完成 104/104；第二 reviewer 可换 reviewer 名称复用同一表单；未声称双人复核完成。

API：`/e3/summary`、`/e3/reviews`、`/e3/reviews/{id}/image`、`PATCH /e3/reviews/{id}`、`/e3/export`、`/e3/figure/{name}`。

验证：104 样本、5 表、5 图加载；图片/PATCH/导出/未复核筛选刷新通过；console 0；前端 build 通过。
