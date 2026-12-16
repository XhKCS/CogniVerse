# CogniVerse 本地 Web 工作台

本报告记录 Phase 6 的可运行应用、真实模型联调结果和部署边界。启动步骤见 [Runbook](../runbook.md)；架构见 [ADR 005](../decisions/005-web-app-architecture.md) 与 [ADR 006](../decisions/006-markdown-notes-and-cropping.md)。

![多区域裁剪与 Markdown 笔记](../../reports/phase6/web-multicrop.png)

截图来自真实服务：在同一张合成图上框选 3 个真实公式区域，BTTR 与 Qwen3-VL 零样本分别识别；右侧结果插入到 Markdown 笔记后，左侧同时显示正文、列表和 KaTeX 公式。界面显示真实时延、revision 短哈希和原始输出折叠，不是预置结果。

![Markdown 渲染](../../reports/phase6/web-markdown.png)

Markdown 预览支持标题、粗体、行内代码、表格、引用、代码块、本机图片、行内/块公式；代码块使用 highlight.js 语法高亮；原始 HTML 经清洗，`<script>` 不执行。

![内容插入与代码高亮](../../reports/phase6/web-content.png)

## 1. 架构

```text
Windows browser
  │  SSH -L 8110:127.0.0.1:8110
  ▼
FastAPI (cv-web, 127.0.0.1:8110)
  ├─ SQLite data/app/cogniverse.sqlite3
  │    notes.content_md  ← Markdown 正文（唯一来源）
  │    jobs/predictions  ← 真实模型输出
  │    photo_formulas/photo_samples ← 120 条实拍标注工作数据
  ├─ images data/app/images/<uuid>.png
  ├─ bounded serial job queue
  │    ├─ HTTP → BTTR worker (cv-bttr, 127.0.0.1:8011, GPU 0; photo binarization)
  │    ├─ HTTP → BTTR seed7 worker (cv-bttr, 127.0.0.1:8014, GPU 0; partner preprocessing)
  │    ├─ HTTP → Qwen zero worker (cv-vlm, 127.0.0.1:8012, GPU 0)
  │    └─ HTTP → Qwen LoRA worker (cv-vlm, 127.0.0.1:8013, GPU 0)
  └─ static React build app/frontend/dist
```

- 模型 worker 各自使用模型环境，Web 环境不安装 PyTorch。
- 四个 worker 常驻 GPU 0；同一 worker 单飞，API 串行调度。
- 注册 `bttr`、`bttr_seed7`、`qwen3vl_zero` 与 `qwen3vl_lora`；`bttr_seed7` 是同伴独立重训的 BTTR，`qwen3vl_lora` 使用同伴 Phase 4 adapter（`checkpoints/qwen3vl_lora/phase4-cv-bundle/`）。前端按 `/models` 自动渲染。
- 顶部三个视图：笔记工作台、实验看板、实拍标注。实验看板只读 `results/runs`、`results/experiment_plan.json`、`checkpoints/bttr` 和 `nvidia-smi`；标注数据存 app DB，只有导出后才冻结成 `photo_test`。
- 零样本与 LoRA 现在都使用 P6 prompt（`chosen_prompt.txt`）和 `image_min_pixels=65536`；
  P6 zero-shot 的 val884 在 v2 层 A 下为 Norm-EM 54.52%，Phase 3 的 P4+1024
  v2 重评分为 55.43%；v1 历史值保留在 `scored-v1/`。详见 [Phase 4 进度](../progress/phase4.md)、[Phase 5 进度](../progress/phase5.md)
  与 [ADR 009](../decisions/009-zero-shot-p6.md)。

## 1.1 指标说明

看板和实验结果中的 **Norm-EM、Raw EM、SER、NED、Render、Failure、p50/p95** 的中文定义、公式和例子见 [指标说明](metrics.md)。最简记法：

- **Norm-EM**：格式化后完全对，主指标，越高越好；
- **Raw EM**：原始字符串完全一致，主要看格式合规；
- **SER / NED**：部分正确的错误程度，越低越好；
- **Render / Failure**：输出能否渲染、失败比例，不等于准确率；
- **p50 / p95**：单卡 batch=1 的推理时延。

## 2. 用户流程

### 2.1 Markdown 笔记

1. 左侧新建/搜索/打开笔记。
2. 中间编辑标题和正文，支持 Markdown、GFM 表格、代码块、`$...$` / `$$...$$` 公式。
3. 编辑/分栏/预览三种视图；自动保存 1.2 s，Ctrl+S 立即保存；切换笔记前先保存。
4. “插入 ▾”菜单：
   - 公式：插入公式块、上传图片识别公式；
   - 内容：插入图片（本地图片上传后插入同源链接）、插入表格（弹框选择行数/列数）、插入代码块；
   - 代码块语言第一项“默认（自动高亮）”，另有 Java、Python、C、C++、JavaScript、TypeScript、JSON、bash；预览用 highlight.js 高亮。
5. 识别结果点“插入到笔记”，按最后光标/选区插入公式块。
6. 预览与编辑使用同样的满宽面板；插入图片上传期间显示“正在上传图片…”和转圈占位。
7. 导出 `.md`（正文原文）或 `.tex`（Markdown 子集 best-effort）。

### 2.2 实验看板

1. 顶部 **实验看板** 或 `?view=experiments`。
2. 每 3 秒刷新：计划状态、已完成 run 的指标表/条形图、BTTR 训练 loss/val 曲线。
3. 实时区显示评测 `predictions.jsonl` 进度、错误数、训练 epoch/step、GPU 显存/利用率、Web 队列。
4. 看板顶部“指标说明”用中文解释 Norm-EM、Raw EM、SER、NED、Render/Failure、p50/p95；完整定义见 [metrics.md](metrics.md)。
4. 官方 test 未启动时显示“等待确认”，不展示预置数字。
5. **实验详情（2026-12-12 新增）**：点击任一已完成 run 的“详情”，可切换同 split 的其他模型 run；逐例显示原测试图片、Gold、模型原始输出、规范化预测、status、编辑距离和结构标签；支持仅看错误、按结构/writer 筛选、搜索 sample；Gold 与预测**同时**显示渲染公式和 Raw 原文，Raw 默认折叠、点击展开，便于看出空格、外层 `$`、花括号和别名等渲染后不明显的差异；并展示按标签/writer 汇总的重灾区和按编辑距离排序的典型 bad case。详情 URL 支持 `?view=experiments&run=<run_id>` 直接打开。 E5 的 21 个 run 也能在详情中查看：后端按 run 的 `data_root` 解析对应退化条件的 manifest，因此显示的是该条件的原图，而不是 canonical 原图。

### 2.3 E3 结构/长度复核

1. 顶部 **E3 复核** 或 `?view=e3`。
2. 顶部显示 E3 状态：自动分组完成、reviewer1 单人复核 104/104、第二 reviewer 待补；显示当前 reviewer 的 `已复核/总数` 进度。
3. “分析结果”直接展示 E1/E2 的结构、train-tertile 长度、E2 writer 表，以及 5 张 E3 图（E1/E2 结构/长度、自动错误类型、跨模型）。
4. 复核工作台：左侧列出固定 seed 的 104 条样本，默认“全部”，可切“未复核/已复核”；可按子集（E1/E2 错误、E1 跨模型、E2 正确 QA）和 sample/gold/pred 搜索。
5. 中间显示原始图、Gold、当前模型输出，以及 M1/M2/M3 并排渲染；**Gold 与每个模型输出都同时显示渲染公式和 Raw**；Gold Raw 来自 manifest `latex_raw`，模型 Raw 来自 `predictions.jsonl` 的 `raw_output`；两者默认折叠、点击展开。
6. 表单可勾选 substitution/missing/extra/structure/invalid/other；选择“擅自化简/纠正”“上下标附着”“分母/根式范围”；E2 还可标 data issue（照片/编号、标签、不可读）。
7. “保存并下一例”标为已复核；“保存草稿”允许先跳过；右上角“导出复核 CSV”导出当前 reviewer 的合并结果，供第二 reviewer 复用。
8. 复核结果写入 `data/app/cogniverse.sqlite3` 的 `e3_reviews` 表，不覆盖原始 `e3_manual_review.csv`；页面显示 reviewer1 单人复核 104/104 已完成，第二 reviewer/双人复核仍待补。

![E3 复核工作台](../../reports/phase6/e3-review-top.png)

### 2.4 photo_test 实拍标注

主采集已改为 **490 条 Markdown 清单**（7 名组员各 70 条，按编号命名照片），
见 [photo_test_490.md](../photo_test_490.md)；平台保留用于单条修补。

1. 顶部 **实拍标注** 或 `?view=annotate`。
2. 120 条公式按六类排列；填写匿名 `writer_id`，选择拍摄条件并上传一张照片。
3. 上传后检查预览，点“标记通过”；可替换/删除/需重拍。
4. 右上角“导出 photo_test”只导出 approved，生成独立 manifest 和 fingerprint；新增照片不改 Phase 1 主 fingerprint。
5. 详细步骤见 [photo_test 标注说明](../photo_test_annotation.md)。

### 2.5 多区域公式识别

1. 右侧上传 PNG/JPEG/WebP（≤10 MB、≤20 MP）。
2. 用工具栏 `−` / `+` / `复位` 缩放（50%–400%）；切到“拖动”可放大后移动画布，切到“框选”后拖拽多个矩形。每个矩形是一个公式区域。“全图”生成整图区域，“清空框选”恢复整图模式。
3. 勾选 BTTR / Qwen 零样本 / Qwen LoRA 中的一个或多个；点击“识别 N 个区域”。
   BTTR worker 对照片类非二值图自动做背景归一化 + Otsu 二值化；Qwen 保持原图。
4. 每个区域单独裁剪为白底 PNG，依次上传、识别；某区域失败不影响其他区域。
5. 每个模型结果显示原始输出、规范化 LaTeX、时延、revision；可编辑、复制、插入笔记。

## 3. API

前缀 `/api/v1`，UUID 资源 ID。

| Method | Path | 说明 |
| --- | --- | --- |
| GET | `/health` | 服务、队列、worker 状态 |
| GET | `/models` | 模型 id、label、status、reason、revision、busy |
| POST | `/images` | multipart 上传，返回 image_id/尺寸/SHA |
| GET | `/images/{id}` | 受控图片预览 |
| DELETE | `/images/{id}` | 未被任务/笔记引用时删除 |
| POST | `/recognitions` | `{image_id, models[]}` → 202 job |
| GET | `/recognitions/{id}` | job 状态 + 逐模型结果 |
| GET | `/recognitions` | 最近任务 |
| GET/POST | `/notes` | 列表/搜索、创建（可带 `content_md`） |
| GET/PATCH/DELETE | `/notes/{id}` | 详情、改名/改正文、删除 |
| POST | `/notes/{id}/items` | 旧公式条目接口；会追加到正文 |
| PATCH/DELETE | `/notes/{id}/items/{item_id}` | 旧条目兼容接口 |
| GET | `/notes/{id}/export?format=md\|tex` | UTF-8 下载 |
| GET | `/experiments/summary` | 只读真实评分汇总（兼容接口） |
| GET | `/experiments/dashboard` | 计划 + 已完成指标 + 训练曲线 + 计划状态 |
| GET | `/experiments/live` | 实时评测/训练进度、GPU、队列 |
| GET | `/experiments/runs/{run_id}` | 单 run 详情：指标、逐例 Gold/预测、tag/writer 重灾区、bad case；支持 `errors_only/tag/writer/q/offset/limit` |
| GET | `/experiments/runs/{run_id}/samples/{sample_id}/image` | 该 run 对应 manifest 的只读原测试图 |
| GET | `/e3/summary?reviewer=...` | E3 分组指标、复核进度、图 URL |
| GET | `/e3/reviews?reviewer=...&subset=&status=&q=&offset=&limit=` | 104 条固定 seed 复核样本及当前 reviewer 状态 |
| GET | `/e3/reviews/{review_id}/image` | 复核样本原图（E1 官方 test / E2 实拍） |
| PATCH | `/e3/reviews/{review_id}` | 保存 error types、特殊标记、data issue、notes、review_status |
| GET | `/e3/export?reviewer=...` | 导出该 reviewer 的合并复核 CSV |
| GET | `/e3/figure/{name}` | 白名单 E3 分析图 |
| GET | `/photo-test/formulas` | 120 条公式及标注状态 |
| GET | `/photo-test/stats` | 待上传/已上传/已通过统计 |
| POST | `/photo-test/formulas/{id}/photo` | 上传/替换一条公式照片 |
| PATCH | `/photo-test/samples/{id}` | 改 writer/状态/备注/拍摄条件 |
| DELETE | `/photo-test/samples/{id}` | 删除标注照片 |
| POST | `/photo-test/export` | 冻结 approved 照片为 photo_test manifest |
| GET | `/photo-test/manifest` | 下载已冻结 photo_test.jsonl |

错误码：400/413/415/422 校验，404 资源不存在，409 冲突，429 队列满，503 模型未就绪，500 脱敏 `INTERNAL_ERROR`。

## 4. 数据与安全

- `notes.content_md` 是笔记正文；`predictions` 保留模型原始输出；用户编辑不修改实验预测。
- 旧 v1 数据库自动迁移：`note_items` 回填为 `$$...$$` 块；迁移只执行一次。
- 上传图片实际解码后重新编码 PNG；随机 UUID 文件名；路径由 DB 的 storage key 决定。
- SQL 全部参数化；外键开启；WAL。
- Markdown 由 `marked` 生成 HTML，经 DOMPurify 清洗；KaTeX `trust=false`；代码块由 highlight.js 高亮。
- 图片只允许通过“插入图片”上传到 `/api/v1/images/` 的同源 PNG（或 data:image）；外部图片标签被移除，避免第三方请求。
- 默认 `127.0.0.1`；CORS 只允许本机端口；错误响应不返回内部路径或 traceback。
- 应用 DB 与 `results/runs` 实验记录分离；Web 层不调用额外大模型改写公式。

## 5. 真实联调结果

| 项目 | 结果 |
| --- | --- |
| 10 次连续单用户请求 | 10/10 completed，两模型每次均 ok |
| BTTR 时延 | median 367.2 ms，max 393.9 ms |
| Qwen 零样本时延 | median 1,509.2 ms，max 1,556.6 ms |
| job 墙钟 median | 3,900.4 ms |
| 多区域裁剪 | 3/3 区域完成；我方 BTTR、同伴 seed7、Qwen 零样本、Qwen LoRA 均返回 |
| BTTR 照片二值化 | 16 张干净 val：原逻辑 9/16，二值化 9/16；照片模拟：0/16 → 9/16；真实照片二值化+宽度上限后更像公式但仍不正确，同图 Qwen 可正确识别 |
| 同伴 BTTR seed7 | Web 只勾选 seed7 上传 `001.jpg`，输出 `k_{0}1+k_{1}(x-1)+k_{1}(x-1)^{3}=0`，与同伴包内结果一致；截图 `reports/phase4/web-seed7-001.png` |
| 裁剪缩放/拖动 | 100%→150% 图片宽 398→597 px；拖动 scrollLeft 100→199；50% 时 199 px；框选仍正常；console 0 |
| 图片 90° 旋转 | 160×100 测试图连续 5 次旋转：尺寸 160×100 ↔ 100×160；四角像素与框选坐标同步；旋转后整图上传尺寸 100×160；console 0（`reports/phase6/web-rotate-result.json`） |
| 缩放后框选坐标 | 150% 且已拖动时，归一化矩形与理论值最大误差 4.8e-7 |
| 区域输出 | `y^{4}+y+1=0`；BTTR `T<E` / Qwen `T\in E`；`\sqrt{9}` |
| 插入与持久化 | 3 个公式块插入；刷新后标题、正文、3 块全部恢复 |
| Markdown 渲染 | 表格/代码/引用/粗体/行内公式/块公式均渲染；`<script>` 不执行 |
| 内容插入 | 图片/表格/代码块均插入；表格弹框 4×5；8 种显式语言 + 默认自动高亮；预览与编辑宽度 798 px 相等 |
| 默认代码块 | 语言下拉第一项“默认（自动高亮）”，插入后自动高亮 |
| 上传占位 | 延迟上传时可看到“正在上传图片…”横幅与预览转圈占位 |
| 插入菜单 | 公式块/上传识别/图片/表格/代码块均存在；代码语言 8 种 |
| 代码高亮 | 8 种显式语言生成 `hljs` + 语言类；默认围栏自动高亮；9/9 有高亮 span |
| 图片/表格 | 本地图片插入并预览；表格渲染；预览宽度与编辑宽度 798 px 相等 |
| LoRA 注册/权重校验 | base revision `ebb281ec…`；adapter SHA `cff9e863…41e4`；revision 带 `+cff9e863…` |
| LoRA CPU 加载 | 504 个 LoRA 张量、33.030M 参数；PEFT 0.18.1 可加载 0.21.0 adapter（仅未知字段 warning） |
| LoRA CPU 单图生成 | 样本 `MfrDB1141`，10.47 s（CPU），输出 `2x+1=3`，GT 一致；仅作链路验证，不是 benchmark |
| 四模型 UI 列表 | 8110 实时 API + 浏览器：四个模型标签均出现；四 worker 就绪后均为 `ready`，console errors 0 |
| Web 四模型真实联调 | 1/1 `completed`；BTTR 368.8 ms、BTTR seed7 408.2 ms、Qwen 零样本 1641.8 ms、Qwen LoRA 1774.0 ms；笔记写入 4 条公式 |
| LoRA 输出示例 | `S=(\sum_{i=1}^{n}\theta_{i}-(n-2)\pi)r^{2}`；该样本零样本原始输出仍带 `$$` 包裹，规范化后相同 |
| 笔记 CRUD/导出 | 创建/改名/搜索/编辑/删除/md/tex 全部成功 |
| E1 官方 test（看板/runner） | 9/9 run，3,332 条/模型；合并 Norm-EM：BTTR 28.57%、零样本 52.31%、LoRA 62.15%；E1-AUX seed7 31.45% 仅附录 |
| 实验看板 | 真实 API 返回全部已评分 run、训练 run、计划项；E1/E2 后 20 个 run；GPU 0/1 读取正常 |
| 实验详情 | 真实 E2 LoRA run：490 样本、80 错误、12 个 bad case；tag/writer 汇总、图片 endpoint、筛选/分页通过；E1 1,199 样本按 nested 筛选 106 条通过 |
| E3 复核工作台 | 104 条样本、5 张分析表、5 张图加载；reviewer1 已完成 104/104；图片 endpoint、PATCH 保存、导出 CSV、筛选刷新通过；console 0 |
| photo_test 标注 | 120 条公式 seed；真实上传/通过/删除 smoke 通过；导出生成独立 manifest/fingerprint 由测试验证 |
| 部分失败 | 停 VLM worker：bttr ok，qwen `MODEL_UNAVAILABLE`，job `partial_failed` |

截图补充：[E3 复核](../../reports/phase6/e3-review-top.png)、[四模型列表](../../reports/phase4/web-four-models.png)、[表格弹框](../../reports/phase6/web-table-modal.png)、[上传中占位](../../reports/phase6/web-uploading.png)、[三模型列表](../../reports/phase4/web-three-models-ready.png)、[裁剪缩放/拖动](../../reports/phase4/web-crop-zoom.png)、[缩放后框选](../../reports/phase4/web-crop-zoom-select.png)。

细节与文件路径见 [Phase 6 进度](../progress/phase6.md)。

## 6. 限制

- 按时间筛选未实现；实验看板已有主表、计划、实时监控和逐例详情。
- 运行中 GPU 任务不可取消；超时后 worker 可能仍在收尾，后续任务等待锁。
- Markdown 预览不渲染外部图片标签，避免第三方请求；正文仍可保留图片链接文本。
- 单用户、本地、无认证；不得公网暴露。
- 服务器 8000 与默认 8100 当前被其他用户服务占用；本报告示例使用 8110，未终止他人进程。
- `.tex` 是 Markdown 子集 best-effort；中文需要 XeLaTeX/LuaLaTeX 与 CJK 宏包（如 ctex），`.md` 才是完整正文。
- 实验看板是文件轮询（3 s），不是进程事件流；训练/评测进程需通过真实 runner 写文件才可见。
- photo_test 已导入 490 张实拍照片并冻结（7 位成员各 70，2026-12-12）；E2 已完成：M1 16.73%、M2 62.45%、M3 83.67%，seed7 附录 6.33%。
- 已注册四个模型；`bttr_seed7` 和 LoRA 都是同伴外部产物，不能把它们的报告数字当作
  本仓库受控结果。公平结论需按 Phase 1 划分重训或按冻结协议重跑官方
  test。零样本与 LoRA 的 prompt 现已统一为 P6，但零样本 Phase 3 指标仍是 P4 历史值。
- BTTR 的 Web 二值化是预处理改进，不是通用照片 OCR：干净 CROHME 路径保持不变，
  照片模拟 0/16→9/16，但 3 张真实上传照片仍输出乱码；照片场景应优先用 VLM。
- Web 四模型单样本联调已通过；但本仓库内部 val 上的 Phase 4 指标仍为
  `NOT_RUN / 不可比`，不能把单样本演示或同伴官方 test 数字当作本仓库结果。
