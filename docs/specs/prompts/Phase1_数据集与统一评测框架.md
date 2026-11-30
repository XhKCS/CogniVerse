# Phase 1 — CROHME 数据工程与统一评测框架

你是 CogniVerse 数据与评测负责人。先读 `AGENTS.md`、两份规格、Phase0 进度与上游 commit。仅完成数据、指标、数据审计及统一推理接口，不正式训练模型。

## 任务

1. 检查 data.zip 实际内容、标注、词表、图像模式、各 split 数量；编写可重复运行的 `prepare` CLI，从验证过的源数据转换为 canonical manifest 和 PNG 图片。源文件只读，安全处理压缩包路径；可信来源的 pickle 才允许加载。对每张图生成唯一 sample_id、source_id、尺寸、hash、latex_raw、latex_target、tags、group/writer ID（未知 null）。对不合法样本记录排除原因，不静默忽略。
2. 按实验方案从官方 train 90/10 生成 train/val；按 writer/group（有则优先），否则 seed=42 分层按长度或结构；保留 test2014/2016/2019 官方测试集。跨 split ID/hash/pHash 审计，发现冲突生成日志、人工审核入口，不能按相同公式文本简单去重。生成 25% train 子集及指纹。实拍模板与复核表，区分 photo_dev/photo_test；不假装已采集数据。
3. 生成 `data/manifests/` 和 `data/sft/`（官方 ShareGPT `conversations` + `images` + `dataset_info.json`），校验图像路径、图片标记数、标签转义、train/val 独立，禁止 test 出现在 SFT 目录。生成标签长度、类别/结构、样本预览、audit JSON 与数据指纹。可选做退化生成工具，参数/seed/源 ID 必须记录。
4. 实现公共 schema、`FormulaRecognizer` adapter 协议与模型注册 ID：bttr/qwen3vl_zero/qwen3vl_lora。预测 JSONL 与 run_meta 按实验方案，推理端不接触 gold。实现单样本与批量 runner、resume、异常写入、split 覆盖率检查、重复 ID/未知 ID/缺失 ID 拒绝或明确失败填充、不可覆盖已存在 run。所有指标独立于模型 tokenizer。
5. 实现 token-aware LaTeX 规范化、统一 tokenizer、Norm-EM、raw EM、SER、NED、failure rate、KaTeX render rate（固定版本的 Node/JS 批量渲染检查；前后端同版本和配置）。保留 raw；不做数学化简或修复。查证 BTTR 官方结构工具是否可运行；不行明确 Norm-EM 与官方指标区别。对超时、空输出、语法错误等按协议计入分母。
6. 使用小型人工构造 fixture 写单测：相同表达式、空输出、差一个符号、插入/删除、反斜杠、`\sin x`/`\sinx`、`\text{a b}`、矩阵、code fence、非法宏、重复/缺失预测、跨 split 泄漏、可重复划分、图片损坏。用手工计算指标核对，不把 fixture 输出写入真实 results。

## 交付与验收

- 数据转换与审计脚本、manifest schema、SFT 格式、数据指纹、数据统计和图、统一指标和 runner、测试、文档与 Phase1 进度。
- 运行真实数据审计（如源可访问）、至少随机检查 20 张 train/val 图文对；人工抽查未实际进行则标 NOT_RUN。运行 pytest/Node 渲染测试并提供实际退出状态。
- 形成 `data_contract`/冻结版本；官方测试集尚不推理。任何无法检查的实际 split/许可标 BLOCKED。明确 Phase2 使用的 train/val 路径与命令。
