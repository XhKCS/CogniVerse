# CogniVerse 本地 Web 应用 Runbook

本 runbook 只针对课程演示：应用绑定服务器 `127.0.0.1`，通过 SSH 端口转发在本地 Windows 浏览器访问。不要把应用端口开放到公网，不要使用 `0.0.0.0`。

## 0. 当前部署事实

| 项目 | 值 |
| --- | --- |
| 服务器项目根 | `/data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse` |
| 服务器用户 / 主机名 | `cxh` / `ubuntu`（SSH 地址以你实际登录的域名为准） |
| 应用端口 | `8110`（`configs/app.yaml` 与启动脚本默认值）；服务器 `8000` 和原 `8100` 当前被其他用户服务占用，不要终止它们 |
| 模型 worker | BTTR 我方 `127.0.0.1:8011`，BTTR 同伴 `8014`，Qwen 零样本 `8012`，Qwen LoRA `8013`（不对外） |
| GPU | 默认 `GPU_ID=0`；GPU 1 上有其他用户进程，不要改默认值去占用 |
| BTTR checkpoint | `checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt` |
| BTTR 配置 | 我方 Web：`configs/bttr_web.yaml`（`binarize: auto`, `max_width: 450`）；同伴：`configs/bttr_seed7.yaml`（`preprocess: partner`）；离线评测：`configs/bttr.yaml`（`binarize: false`） |
| Qwen snapshot | `.cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17` |
| LoRA adapter | `checkpoints/qwen3vl_lora/phase4-cv-bundle/`（SHA `cff9e863…41e4`） |
| 日志 | `reports/phase6/{bttr-worker,bttr-seed7-worker,vlm-worker,lora-worker,api}.log` |
| PID | `.cache/phase6/pids/*.pid` |
| 应用数据 | `data/app/`（SQLite + 用户上传 PNG；`notes.content_md` 保存 Markdown 正文） |

> 2026-12-07 快照：四模型 demo 正在 `127.0.0.1:8110` 运行，BTTR 我方/同伴、Qwen 零样本/
> LoRA 四个 worker 均 `ready`；GPU 0 归本 demo，GPU 1 是他人 vLLM，不要触碰。
> 端口 8100 仍是他人服务，不要重复启动本 demo，也不要终止他人进程。四模型单样本 E2E
> 已通过，见 `reports/phase4/e2e-four-models.json`。新增实验看板与实拍标注页；若当前
> demo 已在运行，不要重复执行 `start_demo.sh`，直接按第 3 节转发 8110 即可。

当前接入 **BTTR（我方 Phase 2）**、**BTTR（同伴 seed7 重训）**、**Qwen3-VL-4B-Instruct 零样本** 与 **Qwen3-VL-4B LoRA** 四个模型。LoRA adapter 来自组内同伴的 Phase 4 交付包；它使用 P6 prompt，且训练
划分与本仓库不同，只用于演示，不能把同伴的官方 test 数字当作本仓库 Phase 4 结果。
详见 [Phase 4 进度](progress/phase4.md) 与 [ADR 007](decisions/007-phase4-lora-bundle-integration.md)。

## 1. 首次准备（服务器上执行一次）

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse

# 检查四个模型和前端产物
test -f checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt
test -f checkpoints/bttr/official-seed7/best.ckpt
test -d .cache/models/Qwen3-VL-4B-Instruct/ebb281ec70b05090aa6165b016eac8ec08e71b17
test -f checkpoints/qwen3vl_lora/phase4-cv-bundle/adapter_model.safetensors

# 构建生产前端（项目自带 Node 22.22.1）
scripts/build_web.sh
```

`build_web.sh` 已固定 Node `v22.22.1`，并在 `node_modules` 不存在时执行 `npm ci`。构建完成应看到 `app/frontend/dist/index.html`。

## 2. 启动应用

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse
scripts/start_demo.sh
```

默认端口已是 `8110`；如需改端口用 `APP_PORT=...`。脚本会：

1. 检查 `8110/8011/8014/8012/8013` 是否被占用；被占用会直接失败，不会杀别人的进程。
2. 在 GPU 0 启动 BTTR worker（约 1–2 s 加载）。
3. 在同一张 GPU 启动同伴 BTTR seed7 worker（约 1–2 s 加载）。
4. 在同一张 GPU 启动 Qwen 零样本 worker（约 30–60 s 加载，约 8.5 GiB）。
5. 在同一张 GPU 启动 Qwen LoRA worker（base + adapter，约 30–90 s，约 8.6 GiB）。
6. 等四个 worker 都 `ready` 后启动 FastAPI。
7. 打印访问地址、日志位置、停止方式和 SSH 转发命令。

四个模型同时常驻约需 19–21 GiB 显存。启动前先看 `nvidia-smi`；脚本要求 LoRA
启动前 GPU 0 至少有 12 GiB 空闲（可用 `LORA_MIN_FREE_MIB` 调整）。不足时用
`ENABLE_LORA=0 scripts/start_demo.sh` 只启动 BTTR 与零样本，界面会把 LoRA 显示为
unavailable；不要去占用 GPU 1 上其他用户的进程。

成功输出类似：

```text
CogniVerse demo is running:
  UI/API : http://127.0.0.1:8110
  logs   : /data/.../reports/phase6
  stop   : scripts/stop_demo.sh
  forward: on your Windows machine run
           ssh -N -L 8110:127.0.0.1:8110 <user>@<server>
```

自定义端口 / GPU：

```bash
GPU_ID=0 APP_PORT=8110 scripts/start_demo.sh   # 8110 已是默认值
```

> 不要设置 `APP_HOST=0.0.0.0`。当前应用没有登录认证，按课程要求只允许 localhost + SSH 转发。

### 2.1 验证服务

在服务器上：

```bash
curl -s http://127.0.0.1:8110/api/v1/health | python3 -m json.tool
curl -s http://127.0.0.1:8110/api/v1/models | python3 -m json.tool
```

四个模型的 `status` 应为 `ready`。若 Qwen 仍在加载，`/models` 会显示 `loading`，等 1–2 分钟再试。

查看日志：

```bash
tail -f reports/phase6/api.log
tail -f reports/phase6/bttr-worker.log
tail -f reports/phase6/bttr-seed7-worker.log
tail -f reports/phase6/vlm-worker.log
tail -f reports/phase6/lora-worker.log
```

## 3. 从 Windows 转发端口

Windows 10/11 自带 OpenSSH 客户端。在你的 Windows PowerShell 中执行（把 `<服务器地址>` 换成你平时 SSH 登录的域名/IP）：

```powershell
ssh -N -L 8110:127.0.0.1:8110 cxh@<服务器地址>
```

- `-N`：只做转发，不打开远端 shell。
- `-L 8110:127.0.0.1:8110`：本机 `8110` → 服务器的 `127.0.0.1:8110`。
- 保持这个 PowerShell 窗口打开；关闭窗口就断开转发。
- 然后在本地浏览器打开 **http://127.0.0.1:8110**。

如果本地 `8110` 已被占用，改用本地 `8080`：

```powershell
ssh -N -L 8080:127.0.0.1:8110 cxh@<服务器地址>
```

浏览器打开 **http://127.0.0.1:8080**。

建议加保持连接参数：

```powershell
ssh -N -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -L 8110:127.0.0.1:8110 cxh@<服务器地址>
```

如果你使用 VS Code Remote-SSH，也可以不用命令行：打开 **Ports** 面板 → **Forward a Port** → 输入 `8110` → 点击本地地址打开。效果与 `ssh -L` 相同。

## 4. 使用流程

界面分三栏：左侧笔记列表，中间 Markdown 编辑器，右侧公式识别。

### 4.1 Markdown 笔记

1. 左侧输入名称并点 **新建**，或点击已有笔记。
2. 中间编辑标题和正文；支持标题、段落、列表、表格、引用、代码块、粗体/斜体、行内代码、链接，以及 `$...$`、`$$...$$`、`\(...\)`、`\[...\]` 公式。
3. 用 **编辑 / 分栏 / 预览** 切换视图；预览用 KaTeX 实时渲染公式。
4. 自动保存 1.2 秒防抖；也可以点 **保存** 或按 Ctrl+S。切换笔记前会先保存。
5. **插入 ▾** 菜单：
   - **公式**：插入公式块（`$$ ... $$`）；上传图片识别公式（打开右侧公式面板）。
   - **内容**：插入图片（选择本地图片，上传后插入同源图片链接）；插入表格（弹框选择行数/列数，行数含表头）；插入代码块（语言下拉第一项“默认（自动高亮）”，另有 Java/Python/C/C++/JavaScript/TypeScript/JSON/bash）。
6. 代码块预览使用 highlight.js 语法高亮；“默认”代码块使用自动高亮；不需要语法正确。也可以直接编辑围栏第一行（三个反引号后写 `python`）来切换。
7. **编辑 / 分栏 / 预览** 三种视图；预览与编辑使用同样的满宽面板。
8. 插入图片上传较慢时，编辑器顶部显示“正在上传图片…”，预览区显示带转圈的占位图；上传完成后占位图替换为真实图片。
9. **导出 .md** 下载 Markdown 正文；**导出 .tex** 下载 best-effort LaTeX 转换。
10. 左侧搜索框按名称过滤；删除按钮删除当前笔记。

### 4.2 多区域公式识别

1. 右侧拖入或选择一张图片（PNG/JPEG/WebP，≤10 MB，≤20 MP）。
2. 图片出现后，可先用裁剪区工具栏的 `−` / `+` 缩放（50%–400%）、`复位`；
   选择 `拖动` 后按住在画布上移动，放大查看细节；选择 `框选` 后在图片上
   **按住拖动**画矩形。可以画多个，每个矩形是一个公式区域。
3. **全图** 生成一个覆盖整图的区域；**清空框选** 恢复“未框选则识别整图”；区域列表可删除单个区域。
4. 勾选 `BTTR（专用基线）`、`BTTR（同伴 seed7 重训）`、`Qwen3-VL-4B-Instruct 零样本`、`Qwen3-VL-4B LoRA 微调` 中的一个或多个；多选为对比模式。
5. 点击 **识别 N 个区域**（未框选时显示 **识别整图**）。每个区域会单独裁剪成白底 PNG，依次上传和识别；某区域失败不影响其他区域。
6. 结果按区域分组，显示状态、revision 短哈希、实测时延、生成 token 数、KaTeX 预览、可编辑 LaTeX、原始输出折叠。
7. 修改 LaTeX 后点 **复制** 或 **插入到笔记**；插入位置为编辑器最后光标/选区。插入后会自动保存。

说明：

- 识别结果不会自动覆盖你正在编辑的正文；只有插入动作会改变正文。
- `raw_output` 永远保留模型原始输出；插入的是你确认/编辑后的 LaTeX。
- 页面展示真实服务状态和真实时延，不显示虚假置信度。
- 多区域按顺序串行识别，总耗时约等于各区域之和。
- BTTR 在 Web 端会对照片类非二值图自动做背景归一化 + Otsu 二值化后再识别；
  canonical CROHME 二值图不受影响。二值化能改善对比度，但真实照片仍可能因
  手写风格/域偏移识别失败；照片场景优先用 Qwen 零样本或 LoRA。
- **零样本与 LoRA 现在都使用 P6**（`cv_bundle/prompts/chosen_prompt.txt`），并且
  `image_min_pixels=65536` 已对齐。Phase 3 的 v2 重评分为 55.43%（v1 历史 53.28%），P6 v2 为 54.52%
  结果；2026-12-07 的 P6 重跑结果见 `results/runs/phase5-vlm-zero-p6-val884/`。
  M3 LoRA 是同伴 adapter，不能替代本仓库 Phase 4 val 指标。
- 四个模型同时识别时，界面会依次串行请求四个 worker；总耗时约等于四者之和。
- Markdown 预览不渲染外部图片标签；如需保留图片链接，写成普通链接文本。

### 4.3 实验看板

顶部 **实验看板**，或直接打开：

```text
http://127.0.0.1:8110/?view=experiments
```

- 每 3 秒刷新；显示 `results/runs/**/scored/metrics.json` 的已完成结果（Norm-EM、Raw EM、SER、NED、p50、n）；
- 主结果条形图、BTTR 训练 loss/validation 曲线；
- 实时监控：评测 run 的 `predictions.jsonl` 行数/总数、错误数、状态；训练 epoch/step/loss；GPU 显存/利用率；Web 队列；
- 实验计划 E1–E7 状态；官方 test 未启动时显示“等待确认”。
- 看板只读文件，不读 app DB 作为实验结果来源。

### 4.4 photo_test 实拍标注

**主流程（490 条批量）**：把 [photo_test_490.md](photo_test_490.md) 发给 7 名组员，
每人 70 条，按编号命名 `1.png` … `490.png`，收齐 zip 后在服务器执行：

```bash
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/import_photo_test_490.py \
  --zip member1.zip --zip member2.zip --zip member3.zip --zip member4.zip \
  --zip member5.zip --zip member6.zip --zip member7.zip
```

脚本校验 1–490 每号恰好一张图，生成 `data/manifests/photo_test.jsonl`、独立
fingerprint 和 `data/processed/images/photo_test/`。之后 `CONFIRM=E2 scripts/run_phase5_e2.sh`。

**补充工具（单条替换）**：顶部 **实拍标注**，或 `http://127.0.0.1:8110/?view=annotate`：

- 预置 120 条公式，适合个别照片重拍/替换；
- 填写匿名 `writer_id`，上传后点“标记通过”；
- 右上角“导出 photo_test”只导出 approved，生成独立 fingerprint；
- 详细说明见 [photo_test_annotation.md](photo_test_annotation.md)。

## 5. 停止应用

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse
scripts/stop_demo.sh
```

脚本只按 `.cache/phase6/pids/*.pid` 停止本脚本启动的进程，不会 `pkill` 其他用户进程。

## 6. 一次性验收命令（可选）

服务器上，应用已启动时：

```bash
cd /data/cxh/other_projects/course_projects/DL-Major-Project/CogniVerse
python3 scripts/check_web_e2e.py \
  --image data/processed/images/val/crohme_officialtrain_101_edwin.png \
  --models bttr bttr_seed7 qwen3vl_zero qwen3vl_lora --repeats 10 \
  --output reports/phase6/e2e-10.json --note
```

它会真实上传、识别 10 次、保存一条笔记并导出 `reports/phase6/phase6-note.{md,tex}`。退出码非 0 表示至少一次任务没有完成/部分失败。

真实浏览器截图（需要 `.cache/playwright-tools`）：

```bash
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/screenshot_web.cjs \
  --image data/processed/images/val/crohme_officialtrain_101_edwin.png \
  --output reports/phase6/web-workbench.png
```

多区域裁剪 + Markdown 笔记 + 插入 + 刷新持久化：

```bash
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/check_web_multicrop.cjs
# 结果：reports/phase6/multicrop-result.json、web-multicrop{,-reload}.png
```

任意 Markdown/表格/代码/公式/XSS 清洗：

```bash
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/check_web_markdown.cjs
# 结果：reports/phase6/markdown-result.json、web-markdown.png
```

插入菜单：

```bash
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/check_web_insert.cjs
# 结果：reports/phase6/insert-menu-result.json
```

图片/表格/代码块插入、8 种显式语言 + 默认自动高亮、预览满宽：

```bash
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/check_web_content.cjs
# 结果：reports/phase6/content-insert-result.json、web-content.png
```

裁剪区缩放/拖动与坐标不变性：

```bash
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/check_web_crop_zoom.cjs
# 结果：reports/phase4/crop-zoom-result.json、web-crop-zoom.png
```

同伴 BTTR seed7 的 Web 上传测试：

```bash
NODE_PATH="$PWD/.cache/playwright-tools/node_modules" \
  node scripts/check_web_seed7.cjs
# 结果：reports/phase4/web-seed7-001.json、web-seed7-001.png
```

## 7. 故障排查

| 现象 | 检查 / 处理 |
| --- | --- |
| `port ... already in use` | 已有旧 demo 或别的服务占用。先 `scripts/stop_demo.sh`；仍占用则换 `APP_PORT=8080`，SSH 转发也改 8080。不要杀别人的进程。 |
| 页面 503「前端尚未构建」 | 运行 `scripts/build_web.sh`。 |
| `/models` 里某模型 `unavailable` | 看 `reports/phase6/*-worker.log`；常见原因是 checkpoint/snapshot 路径不存在、上游 BTTR commit 不匹配、CUDA 不可用。 |
| Qwen 一直 `loading` | 首次加载约 30–60 s；若超过 4 分钟，看日志是否有 OOM 或 snapshot 缺文件。 |
| LoRA `unavailable` / 加载失败 | 看 `reports/phase6/lora-worker.log`；确认 adapter SHA 为 `cff9e863…41e4`，base snapshot 存在，PEFT 能加载。加载时会校验 `adapter_sha256`。 |
| `CUDA out of memory` | GPU 0 被其他任务占用。四模型常驻需约 19–21 GiB；用 `nvidia-smi` 查看。不要终止他人进程，也不要未经允许占用 GPU 1。 |
| 识别 `TIMEOUT` | 单模型默认 120 s。大图或 GPU 拥塞时可能超时；任务会标失败，不会伪造结果。稍后重试。 |
| BTTR 对照片输出乱码 | Web 已默认自动二值化（`configs/bttr_web.yaml`）；若仍失败，多半是手写风格/域偏移，不是预处理漏了。用 Qwen 零样本或 LoRA 对照，或重新框选更紧的区域。离线评测仍用 `configs/bttr.yaml`（不二值化）。 |
| SSH 转发后打不开 | 确认 PowerShell 的 `ssh -L` 仍在运行；确认服务器 `curl http://127.0.0.1:8110/api/v1/health` 正常；浏览器用 `http://127.0.0.1:8110` 而不是 `https`。 |
| 上传报 415/422/413 | 415=格式不支持（只收 PNG/JPEG/WebP）；422=文件无法解码或像素超限；413=超过 10 MB。 |
| 多区域识别很慢 | 区域按顺序串行；减少区域数、缩小框选范围，或只勾选一个模型。 |
| Markdown 图片不显示 | 预览只显示通过“插入图片”上传到本机的 `/api/v1/images/...` 图片；外部图片标签会被移除以避免第三方请求。 |
| 旧笔记没有正文 | Phase 6 迁移会把旧公式条目回填为 `$$` 块；若仍为空，检查 `data/app/cogniverse.sqlite3` 的 `user_version` 与 `notes.content_md`。 |
| 导出返回 409 | 笔记正文为空。先写内容或插入公式。 |

## 8. 安全边界

- 默认只绑定 `127.0.0.1`；不要改公网、不要关闭 SSH 转发直接暴露端口。
- 上传图片重新编码为 PNG，随机 UUID 文件名；DB 只存相对 key，禁止路径遍历。
- 后端不执行用户 LaTeX 或 shell；KaTeX `trust=false`，拒绝危险宏；导出只是文本。
- 错误响应不回传内部路径；worker 的 `/health` 只暴露模型 ID、revision、状态和忙闲。
- 用户图片存 `data/app/images`，可用图片删除接口清理未被引用文件；应用 DB 与实验 `results/` 分离。
