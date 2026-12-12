# ADR 012：photo_test 标注平台与实验看板

日期 2026-12-07。状态：accepted。

## 背景

Phase 5 需要独立实拍 `photo_test`，但当前采集未完成；同时 SRS FR-09 只要求一个实验看板，现有实现只有一个只读 `/experiments/summary`，没有前端页面，也不能实时监控训练/评测。

用户决定：

- 不自己训练 VLM LoRA，直接使用同伴 adapter 作为 M3；
- P6 零样本重跑一次；
- 真实照片采集暂缓，但先准备约 120 条公式和 Web 标注平台；
- 官方 test 正式启动前等待确认；
- 基于 FR-09 做完整实验看板，包含结果和实时监控。

## 决策

### 1. photo_test 使用独立 freeze

不修改 `data/dataset_fingerprint.json`。新增：

- `data/photo_test/formulas.json`：120 条公式；
- `data/photo_test/fingerprint.json`：导出清单的独立 SHA；
- `data/manifests/photo_test.jsonl`：导出后生成。

`cogniverse.data.manifest.frozen_manifest` 对 `photo_test` 走独立 fingerprint 分支。这样 Phase 2/3 历史 run 的 `dataset_sha256` 不会因为新增照片而失效。

### 2. 标注数据存 app DB，导出后才是实验数据

`photo_formulas` / `photo_samples` 存在 `data/app/cogniverse.sqlite3`，与笔记、识别任务同一 DB。只有点击“导出 photo_test”后，才把 approved 样本复制到 `data/processed/images/photo_test/` 并冻结 manifest。

理由：标注是用户工作数据，实验数据必须是显式冻结产物；避免每次上传都改变实验 fingerprint。

### 3. 只导出 approved

上传后状态是 `uploaded`；用户检查方向、完整性后点“标记通过”变 `approved`。导出只接受 approved，并要求非空 writer_id。允许 `rejected` 表示需要重拍。

### 4. 看板以文件为事实来源

看板不读取 Web SQLite 作为实验结果来源；只读：

- `results/experiment_plan.json`；
- `results/runs/**/scored/metrics.json`；
- `results/runs/**/run_meta.json` + `predictions.jsonl`；
- `checkpoints/bttr/*/{run_meta,summary,curve,steps}`；
- `nvidia-smi`。

理由：实验结果必须能由 run_meta + raw predictions 回溯；app DB 只用于用户数据和标注。

### 5. 实时监控用轮询而不是后台事件总线

每 3 s 轮询文件/GPU。runner 已对每条 prediction flush+fsync，训练 steps 也落盘；对课程单用户场景足够。避免引入额外进程、消息队列或常驻监控服务。

## 后果

- photo_test 的提取/导出有明确人工关口，不会把未检查照片混入 test；
- 标注平台可以离线使用，上传不依赖模型 worker；
- 看板在官方 test 尚未启动时显示 `PLANNED/BLOCKED`，不会伪造结果；
- 新增 DB schema v3；旧 v2 数据库自动建表，不迁移或删除已有笔记；
- 导出需要至少一条 approved；未达到 80 条最低要求时仍可导出小样本用于调试，但 E2 不得标 PASS。

## 2026-12-08 后续

主采集改为 490 条批量清单（7 人 ×70，按编号命名），见
[photo_test_490.md](../photo_test_490.md)；Web 120 条平台保留为单条修补。矩阵/多行
不进入主测试，单独放诊断附录。本 ADR 的 120 条决策作为平台实现记录保留。

## 相关

- [Phase 5 进度](../progress/phase5.md)
- [标注操作说明](../photo_test_annotation.md)
- [数据契约](../data_contract.md)
- [Web 报告](../report/web_app.md)
