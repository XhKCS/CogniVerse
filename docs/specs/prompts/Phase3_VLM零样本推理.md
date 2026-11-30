# Phase 3 — VLM 零样本识别与推理协议冻结

你是视觉语言模型推理负责人。先阅读 AGENTS、两份规格、Phase0/1 与 BTTR 接口。实现 Qwen3-VL-4B-Instruct 零样本推理；不训练模型、不正式运行官方 test。

## 任务

1. 核对 Phase0 锁定的 base 模型路径/revision、processor 和官方 chat template；用 Transformers 正确加载（按实际版本的 Qwen3VL 类或兼容 Auto 类），BF16/FP16 检查，输入单张图、文本指令，正确移动张量、仅解码新生成 token。先运行少量 val 真实推理。
2. 使用实验方案固定英文转写 prompt：不求解、化简、改正，不输出解释。固定 `do_sample=false`、max_new_tokens（根据 train/val 长度）、图像像素预算、batch=1 主效率设置。不得加入 few-shot、OCR 或二次 LLM 修复。模型输入的 resize 与模板记入 run_meta。只在 train/val 小样本进行合理配置检查，不能根据 test 调整。
3. 完成 `qwen3vl_zero` adapter，复用 Phase1 runner、schema 与指标。记录所有原始输出、解析结果、截断和无效输出，OOM/timeout/error 处理。实现可恢复的批量 val 推理；输出逐样本预测、效率测试和 10–20 条错误分析样例（真实数据）。
4. 将 base model、prompt、processor、generation、image 配置冻结到 `configs/vlm_zero.yaml` 和共享 VLM config；为 Phase4 提供一致设置。验证模型不会误把输入提示词当作生成结果。记录是否存在较长公式截断，必要时只在 val 修改上限后同步 M3。
5. 与 Phase2 的接口保持一致，并为后续独立 worker 提供最小命令；不因 vLLM 依赖问题更改系统环境，先采用 Transformers。

## 验收

- 零样本 adapter、配置、批量推理命令、真实 val 结果和元数据、错误分析、Phase3 文档。模型不可获得时给出实际阻塞和待执行命令，不能用 mock 伪称零样本结果。
- 检查同一 sample_id、相同基础模型 revision 和后续 LoRA prompt/processor 一致。官方 test 暂不运行；记录冻结配置 hash。
