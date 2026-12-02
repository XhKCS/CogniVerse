# Phase 4 VLM 切片报告（同伴成果副本）

本目录是组内另一位同学 `CogniVerse_VLM_phase4_bundle.zip` 中报告的**原样副本**，
用于保留交付证据。它不是本仓库运行的实验，数字不得计入本仓库的 Phase 3/4 对比。

- 来源包：`CogniVerse_VLM_phase4_bundle.zip`（解压为 `cv_bundle/`）
- `RUN_REPORT.md`：交付包总览
- `零样本评测报告.md`：同伴零样本 P6 结果
- `微调评测报告.md`：同伴 LoRA epoch3 结果
- `实验日志.md`：训练与评测过程记录
- `执行规划.md`、`微调方案.md`、`上传手册.md`：同伴的执行计划、训练方案与交付说明
- 评测 JSON 副本：`reports/phase4/eval_json/`
- Adapter：`checkpoints/qwen3vl_lora/phase4-cv-bundle/`（SHA `cff9e863…41e4`）
- 同伴的静态结果页 `webviz/` 保留在原 `cv_bundle/webviz/`，未复制进应用；它缺
  3332 张原图，且属于外部结果，避免与本仓库实验看板混淆。

关键差异（详见 `docs/progress/phase4.md` 与 ADR 007）：

1. 同伴使用 P6 prompt（角色句 + 本仓库四行 prompt）；本仓库 Phase 3 原用四行
   `vlm-zero-prompt-v1`，2026-12-03 已按用户要求切换为 P6（Phase 3 历史指标未重跑）；
2. 同伴按 8194/441/200 自行划分 CROHME train，本仓库按 7,951/884 划分；本仓库
   val 884 全部落在同伴的训练/验证/prompt 池中，不能用于公平比较；
3. 同伴报告的是官方 test 2014/2016/2019 的结果，本仓库官方 test 仍为 `NOT_RUN`。
