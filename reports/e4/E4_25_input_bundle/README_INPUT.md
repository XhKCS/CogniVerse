# E4 25% 训练输入包（冻结）

本目录是 `CogniVerse` 团队交付给 LoRA 训练同伴的 E4 25% 单臂输入包。请先阅读团队提供的
`docs/e4/E4_25_training_guide.md`（或随包提供的同一文档），不要改动本目录内的数据文件。

- `e4_25_train.jsonl`：1,988 条训练样本，字段 `{id, image, gt, gt_tokens}`，与同伴 `train_lora.py` 的输入 schema 对齐。
- `e4_25_val.jsonl`：884 条内部验证样本，字段同上；只用于训练监控与选模。
- `processed/images/`：上述 2,872 条样本的 canonical PNG（白底黑字），路径相对本目录。
- `prompt_p6.txt`：冻结 P6 prompt。
- `manifests/` 与 `sft_e4/`：原始冻结清单、ShareGPT 导出与 audit，供核验。
- `tools/score_e4_val.py`：基于项目层 A 规范化器的验证集评分辅助脚本。
- `CHECKSUMS.sha256`：本目录文件校验值。

训练时请使用本目录作为当前工作目录，或把 JSONL 中的 `image` 路径改成你的绝对路径；不要修改图片、标签、划分或 prompt。
