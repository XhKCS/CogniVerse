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
- 零样本与 LoRA 现在都使用 P6 prompt（`chosen_prompt.txt`）；Phase 3 的 val884
  53.28% 是旧四行 P4 的历史结果，未用 P6 重跑。详见
  [Phase 4 进度](../progress/phase4.md) 与 [ADR 009](../decisions/009-zero-shot-p6.md)。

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

### 2.2 多区域公式识别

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
| GET | `/experiments/summary` | 只读真实评分汇总（前端看板未做） |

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
| 部分失败 | 停 VLM worker：bttr ok，qwen `MODEL_UNAVAILABLE`，job `partial_failed` |

截图补充：[四模型列表](../../reports/phase4/web-four-models.png)、[表格弹框](../../reports/phase6/web-table-modal.png)、[上传中占位](../../reports/phase6/web-uploading.png)、[三模型列表](../../reports/phase4/web-three-models-ready.png)、[裁剪缩放/拖动](../../reports/phase4/web-crop-zoom.png)、[缩放后框选](../../reports/phase4/web-crop-zoom-select.png)。

细节与文件路径见 [Phase 6 进度](../progress/phase6.md)。

## 6. 限制

- 90° 旋转未实现；按时间筛选、实验看板前端未完成。
- 运行中 GPU 任务不可取消；超时后 worker 可能仍在收尾，后续任务等待锁。
- Markdown 预览不渲染外部图片标签，避免第三方请求；正文仍可保留图片链接文本。
- 单用户、本地、无认证；不得公网暴露。
- 服务器 8000 与默认 8100 当前被其他用户服务占用；本报告示例使用 8110，未终止他人进程。
- `.tex` 是 Markdown 子集 best-effort；中文需要 XeLaTeX/LuaLaTeX 与 CJK 宏包（如 ctex），`.md` 才是完整正文。
- 已注册四个模型；`bttr_seed7` 和 LoRA 都是同伴外部产物，不能把它们的报告数字当作
  本仓库受控结果。公平结论需按 Phase 1 划分重训或按冻结协议重跑官方
  test。零样本与 LoRA 的 prompt 现已统一为 P6，但零样本 Phase 3 指标仍是 P4 历史值。
- BTTR 的 Web 二值化是预处理改进，不是通用照片 OCR：干净 CROHME 路径保持不变，
  照片模拟 0/16→9/16，但 3 张真实上传照片仍输出乱码；照片场景应优先用 VLM。
- Web 四模型单样本联调已通过；但本仓库内部 val 上的 Phase 4 指标仍为
  `NOT_RUN / 不可比`，不能把单样本演示或同伴官方 test 数字当作本仓库结果。
