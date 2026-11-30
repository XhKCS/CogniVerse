# 上游来源与版本

| 上游 | 锁定版本 | 本机路径 | 许可与用途 |
| --- | --- | --- | --- |
| BTTR | `43cabd43a3447ed62900182826325bd8810b9238` | `third_party/BTTR/` | MIT 代码许可原文见 `BTTR.LICENSE`（保留上游的版权占位符）。M1 使用原始模型、训练损失、优化器和双向解码。[仓库](https://github.com/Green-Wood/BTTR/tree/43cabd43a3447ed62900182826325bd8810b9238) |
| BTTR 随附数据 | 26,306,075 bytes，SHA256 `e6404e6ae6db7d93a10c75f1edc3e6d81bda100f42a0a67a3944a0965a05ce` | `third_party/BTTR/data.zip` | 课程指定的预处理数据包。按原始 CROHME 来源归属，课堂非商业实验中本地使用。[数据包](https://github.com/Green-Wood/BTTR/blob/43cabd43a3447ed62900182826325bd8810b9238/data.zip) |
| CROHME 官方原始集合 | TC11 2019 汇总发布 v1，含 2014、2016、2019 等年份 | Phase 1 如用于结构评测，可保存到 `data/raw/TC11_package_CROHME2019.zip` | 原始轨迹与标注支持来源、分组及结构评测核对。[RIT 数据入口](https://www.cs.rit.edu/~dprl/software.html) · [TC11 发布与 CC BY-NC-SA 3.0](https://tc11.cvc.uab.es/datasets/ICDAR2019-CROHME-TDF_1) |
| LLaMA-Factory | `1dd33bae0f560f05549a9fd9a9492348ee2589a6`，包 `0.9.6.dev0` | `third_party/LlamaFactory/` 供源代码核查，实际环境从同 SHA 安装 | Apache-2.0 原文见 `LlamaFactory.LICENSE`。M3 使用上游 SFT/LoRA 流程。[源码与模板](https://github.com/hiyouga/LlamaFactory/tree/1dd33bae0f560f05549a9fd9a9492348ee2589a6) |
| Qwen3-VL-4B-Instruct | `ebb281ec70b05090aa6165b016eac8ec08e71b17` | `.cache/models/Qwen3-VL-4B-Instruct/<revision>/` | 模型卡标 Apache-2.0，M2/M3 共享该 BF16 权重、processor、tokenizer 与配置。[模型卡](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct/tree/ebb281ec70b05090aa6165b016eac8ec08e71b17) |

上游克隆与本地数据、权重受 `.gitignore` 管理。两份代码许可原文与对应提交一同保留。BTTR 兼容层见 [ADR 002](../docs/decisions/002-bttr-compatibility.md)。
