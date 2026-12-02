# ADR 005：本地 Web 工作台的进程与存储边界

日期 2026-12-01。状态：已采用。笔记模型与多区域裁剪的后续变更见 [ADR 006](006-markdown-notes-and-cropping.md)。

## 背景

Phase 6 需要在同一台 A100 服务器上提供本地上传、BTTR/Qwen 零样本识别、LaTeX 编辑预览、笔记和导出。项目已有三个独立 uv 环境（`cv-bttr`、`cv-vlm`、`cv-web`），上游 BTTR 和 Qwen 依赖较重，Web 环境不应安装 PyTorch，模型环境也不应额外引入 Web 框架。课程演示只允许单用户、localhost/SSH 转发和串行 GPU 推理。

## 决策

1. **模型 worker 是独立进程，不是 Web 进程内的线程。**
   - `src/cogniverse/workers/model_worker.py` 只用 Python 标准库 `http.server`，在 `cv-bttr` / `cv-vlm` 中运行。
   - worker 在启动时通过命令行固定一个模型、一个本地 artifact 和配置文件；HTTP 请求不能指定模型路径、命令或 URL。
   - worker 先启动 HTTP 服务，再在后台线程加载模型；`/health` 报告 `loading/ready/error` 和 `busy`。
   - 每个 worker 用非阻塞锁保证同一时刻只有一个 GPU 推理；忙时返回 503，API 等待而不是重复抢占 GPU。

2. **FastAPI 只做 API、队列和静态文件。**
   - `app/backend/cogniverse_app` 使用 FastAPI + Pydantic + 标准库 `sqlite3` + Pillow + PyYAML。
   - 不引入 SQLAlchemy/Celery/Redis；单用户课程演示不需要额外基础设施。
   - 后端通过 `urllib` 调 worker，不把模型代码 import 进 `cv-web`。

3. **任务队列持久化在 SQLite，串行 dispatch。**
   - `jobs` 和 `predictions` 行在提交时写入；`pending → running → ok/invalid/timeout/error`。
   - 后台单线程按队列顺序处理；每个 job 内多模型也串行。
   - 队列上限 `queue_max_jobs`，满时 API 返回 429。
   - 重启时把遗留 `running` 标为 `failed/INTERRUPTED`，重新调度 `queued`；不重放可能仍在 GPU 上执行的 `running` 请求。
   - 部分模型失败保留成功结果，job 为 `partial_failed`。

4. **前端 React + TypeScript + Vite，生产构建由 FastAPI 托管。**
   - `app/frontend` 使用 React 19、Vite 8、KaTeX 0.19.1；样式为学术工具风格，响应式。
   - `scripts/build_web.sh` 构建到 `app/frontend/dist`；FastAPI 挂载 `/assets` 并对 SPA 路径回退 `index.html`。
   - 生产只暴露一个 `8000` 端口，便于 SSH 单端口转发；开发时 Vite 也可 proxy 到 8000，但不是交付路径。

5. **用户数据与实验数据分离。**
   - 上传图片重新编码为 PNG，随机 UUID 文件名，存 `data/app/images`；DB 只存相对 storage key。
   - 模型预测保留 `raw_output` 和规范化 `latex_pred`；用户编辑只写入笔记正文，不修改 prediction。AD6 已把笔记正文改为 `notes.content_md`（Markdown），`note_items` 仅保留旧接口兼容。
   - 导出为 UTF-8 Markdown/TeX 文本；KaTeX `trust=false`，后端拒绝 `\input` 等危险宏。
   - 应用 DB 不作为实验结果来源；实验仍以 `results/runs/*/predictions.jsonl` 为准。

6. **Phase 6 先接入两个模型，Phase 4 后增加第三个。**
   - `bttr` 使用 Phase 2 `best-025-006786.ckpt`；`qwen3vl_zero` 使用 Phase 3 冻结的 base revision 与 prompt。
   - `qwen3vl_lora` 已作为第三个 worker 接入（同伴 adapter，端口 8013）；前端按模型列表渲染，协议不变。详见 ADR 007。
   - 不在 Web 层调用额外大模型改写公式，不做静默 fallback。

## 后果

- 首次启动有冷加载时间（Qwen 约数十秒），UI 显示 `loading`；推理时延与离线 runner 同量级。
- 单卡上 BTTR 与 Qwen 同时常驻约 15–17 GiB；再加 LoRA worker 约 18–20 GiB。A100 80GB 足够，但其他用户占卡时启动脚本会提示显存。
- HTTP 超时后 worker 可能仍在收尾；API 将结果标 `TIMEOUT`，后续请求会等待 worker 锁，不会并发送第二份 GPU 任务。课程演示接受这一限制，未实现 GPU 进程强杀。
- 未实现 P1 的裁剪/旋转和实验看板；笔记搜索、删除、导出已实现。裁剪旋转留待后续，不冒充已完成。
- 自定义 worker 协议比通用推理服务器简单，但只适合本机单用户；若未来多用户或公网部署，需要认证、TLS、独立队列和进程隔离，已超出课程边界。
