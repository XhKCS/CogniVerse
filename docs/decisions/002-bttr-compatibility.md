# ADR 002｜用原版 BTTR 模型接入单卡 Lightning 2 训练

日期 2026-11-30 · 状态 Phase 0 smoke 已采用；Phase 2 单卡训练方案见 [ADR 004](004-bttr-phase2-training.md)

## 已确认的上游行为

| 位置 | 原始行为 | CogniVerse 接入 |
| --- | --- | --- |
| `train.py`、`requirements.txt`、`config.yaml` | `pytorch_lightning.utilities.cli.LightningCLI`，Lightning 1.3.5，jsonargparse 3.9.0。README 指定 Python 3.7 / PyTorch 1.7.0。示例 YAML 设四卡 DDP、300 epoch、每 2 epoch 验证 | 隔离环境使用 Lightning 2.5.5、PyTorch 2.8.0+cu128。项目入口显式构造 Trainer，单卡为 `accelerator="gpu", devices=1`。如继续沿用上游 CLI，迁移至 `pytorch_lightning.cli.LightningCLI`，删除 `checkpoint_callback` 并用 `strategy` 配置 DDP |
| `bttr/datamodule/datamodule.py` 和 `config.yaml` | `setup("fit")` 从 `train` 加载训练，从 `self.test_year` 加载验证。`setup("test")` 读取同一年。构造器需要字符串，YAML 样例写 `2014`。ZIP 年份目录为 `2014/` 等 | Phase 0 只读取 `train/` 中明确留出的样本。正式训练从 Phase 1 manifest 注入 train/val，保留官方三个 test 供冻结后的评测 |
| `bttr/lit_bttr.py` 与 `bttr/utils.py` | `ModelCheckpoint` 监控 `val_ExpRate` 取最大值。上游 ExpRate 比较 token 序列，配置不等价于官方结构评测。Adadelta 初始 lr=1、eps=1e-6、wd=1e-4，ReduceLROnPlateau 按 `val_ExpRate` 降低 lr | smoke 复用原训练步骤、调度器、验证步骤及保存重载。正式选模使用内部 val 的项目 Norm-EM，并显式传入 `batch_size=len(batch)`，以可靠记录变长 batch 聚合损失 |
| `test.py`、`LitBTTR.test_epoch_end` | `Trainer(gpus=1)`、硬编码 checkpoint、旧 `test_epoch_end` 写 `result.zip` | Phase 0 从 `Trainer.fit` 进入，兼容子类用 `Batch.to(device)`。项目评测通过 adapter 逐样本生成预测，若后续保留 Lightning 测试入口，用 `on_test_epoch_end`、明确收集结果 |
| `LitBTTR.beam_search`、`bttr/model/pos_enc.py` | 便捷入口创建 long mask，位置编码对 mask 用 `~` 反掩码；常规 collate 产 bool mask，前向和解码始终应使用此语义 | smoke 直接调用核心 `BTTR.beam_search` 并沿用 collate 产出的 bool mask。保留一次仅单图的语义，预测层应显式构造 bool mask |
| `bttr/model/`、`bttr/utils.py` | DenseNet 编码、二维位置编码、encoder mask、共享 Transformer decoder；L2R 用 SOS→EOS，R2L 反序并交换端点；两方向分别 beam search，由对侧 teacher-forced 序列对数分数重排，合并候选后除以长度的 alpha 次方 | 直接导入锁定源码。保留网络、词表、双向交叉熵、参数命名、beam 及 checkpoint 格式。短 smoke 只将 beam=3、max_len=16、epoch=1，正式默认仍见配置 |

源码路径及行为对应 [锁定的 BTTR 代码](https://github.com/Green-Wood/BTTR/tree/43cabd43a3447ed62900182826325bd8810b9238)。旧 CLI 在现代环境的首个实际错误保存在 [CLI 日志](../../reports/phase0/bttr_upstream_cli.log)。空 dataloader 的旧 hook 验证见 [测试入口日志](../../reports/phase0/bttr_upstream_hook.log)。

## 接入验收与备选

- Phase 2 用相同上游架构在 32–64 条内部 train 过拟合，检查 loss、权重更新、解码和内部 val 精度。把 `data_iterator` 默认丢弃超长表达式、超大图像和预分 batch 的行为改为显式审计，评测需覆盖全部冻结样本。
- 若两个工作日内现代 Trainer 迁移仍卡住，先隔离 datamodule、checkpoint／scheduler 的错误，再保留 `BTTR`、词表及双向损失，必要时用 PyTorch loop 验证相同 fixture 的 loss、梯度和 decode。仍无法复现时，向老师确认是否接受同作者 CoMER 的 BTTR 系模型并记录方法差异。[CoMER 官方仓库](https://github.com/Green-Wood/CoMER)
