# BTTR 手写数学公式识别 — 打包说明

本包是 BTTR（Green-Wood/BTTR @ `43cabd43`，官方代码零修改）重训主线的完整可运行交付：
训练好的 checkpoint、训练/评测/推理脚本、数据与数据处理脚本。不含 VLM 相关内容。

本文档只讲怎么运行。

## 1. 包内容

```
bttr_bundle/
├── checkpoints/official-seed7/   训练好的模型
│   ├── best.ckpt                 best checkpoint（epoch44，内部 val441 ExpRate 0.5669）
│   ├── run_meta.json             训练溯源（命令/数据 SHA/环境/ckpt SHA256）
│   └── curve.jsonl               逐 epoch 训练曲线
├── scripts/                      全部运行脚本
│   ├── bttr_setup_env.sh         环境准备（补装 Lightning 四件套）
│   ├── bttr_setup_upstream.sh    上游代码/词表/数据 SHA 校验
│   ├── bttr_official.sh          总入口：smoke | main | resume | sha | eval
│   ├── bttr_train_official.py    训练驱动（官方 LitBTTR + 内部 val441 选模）
│   ├── bttr_eval_official.py     评测驱动（官方 beam 解码口径）
│   ├── bttr_infer_image.py       单图推理（自动二值化预处理）
│   ├── bttr_image_norm.py        手写图 Otsu 二值化归一化
│   ├── bttr_ckpt_sha.py          checkpoint SHA256 登记
│   └── prepare_data.py + latex_utils.py   白名单数据准备
├── third_party/BTTR/             上游官方代码（零修改；不含 .git 与 data.zip）
├── data/
│   ├── data.zip                  CROHME 官方数据包（SHA e6404e6a…，与训练一致）
│   ├── processed/                train/val/test_{2014,2016,2019}.jsonl 白名单
│   └── test_image/               001–004.jpg 手写公式样例
└── results/official-eval/        已训模型三个测试集的官方口径评测产物（参考）
```

## 2. 环境准备

要求：python 3.11+、torch 2.x（CUDA 12.x，实测 2.9.1+cu128）、torchvision、PIL、numpy、pyyaml；
另需 4 个小包（pytorch-lightning 2.5.5 / torchmetrics 1.8.2 / einops 0.8.1 / editdistance 0.8.1），
由脚本自动补装。有 GPU（显存 ≥12GB）用 GPU，没有也能跑（smoke/推理可 CPU，训练建议 GPU）。

```bash
export PY=/path/to/python        # 不设则用 python3
bash scripts/bttr_setup_env.sh       # 补装缺包并验证 import
bash scripts/bttr_setup_upstream.sh  # 校验上游代码/词表/data.zip SHA
```

## 3. 冒烟（可选，约 3–5 分钟）

```bash
GPU=0 bash scripts/bttr_official.sh smoke
```

先 CPU 微跑再 GPU 短跑，验证训练通路；产物在 `checkpoints/smoke-official*/`，
确认后可删除。

## 4. 训练

```bash
GPU=0 bash scripts/bttr_official.sh main     # nohup 后台，日志 logs/official/train.log
# 可覆盖: EPOCHS=60 MAXTIME=43200 EARLY=10 VAL_EVERY=5
tail -f logs/official/train.log              # 跟踪进度
GPU=0 bash scripts/bttr_official.sh resume   # 中断后续训
bash scripts/bttr_official.sh sha            # 结束后把 ckpt SHA 记入 run_meta.json
```

复现配置：seed7 / fp32 / bs8 / 60 epochs / 每 5 epoch 验证 / 早停 10 次验证 / 12h Timer，
选模 = 内部 val441 官方 beam10/200 ExpRate。原 run 12h Timer 触发，best=epoch44，
val ExpRate 0.5669。

## 5. 评测（官方口径 beam10/max_len200/α=1.0）

```bash
# 默认评测已训好的 checkpoints/official-seed7/best.ckpt
SPLITS=val bash scripts/bttr_official.sh eval
SPLITS=test_2014,test_2016,test_2019 bash scripts/bttr_official.sh eval
```

产物在 `results/official-eval/`（每 split 一个指标 json + 逐样本 preds.jsonl）。
已训模型的参考成绩：

| split | n | ExpRate |
|---|---|---|
| val（内部 441） | 441 | 0.5669 |
| test_2014 | 986 | 0.3327 |
| test_2016 | 1147 | 0.3182 |
| test_2019 | 1199 | 0.2961 |

（test_2014 有 1 条样本被官方管道丢弃（>320k px），preds 中以空预测占位并显式记录。）

## 6. 单图推理（含手写图二值化）

```bash
CUDA_VISIBLE_DEVICES=0 python scripts/bttr_infer_image.py data/test_image/001.jpg
# 多图 / CPU / 指定 ckpt：
python scripts/bttr_infer_image.py --device cpu data/test_image/001.jpg data/test_image/002.jpg
python scripts/bttr_infer_image.py --ckpt checkpoints/official-seed7/best.ckpt img.jpg
```

预处理：`bttr_infer_image.py` 默认调用 `bttr_image_norm.py` 的归一化（即当时修复实拍图
乱码所写的二值化脚本，逻辑原样抽出）：

1. 按四边亮度判极性，亮底自动反相；
2. 单行横长条公式（高>120 且宽高比≥3）等比归一到高 100px（对齐 CROHME 训练尺度）；
3. Otsu 全局阈值二值化为黑底白字。

输入若是已经是黑底白字的 CROHME 分布 BMP/PNG，加 `--no-norm` 跳过。
只想看二值化效果时可单独运行：

```bash
python scripts/bttr_image_norm.py my_photo.jpg -o preview.png
```

已实测 `data/test_image/`（本机 GPU，beam10/200）：

| 图 | 模型输出 |
|---|---|
| 001.jpg | `k _ { 0 } 1 + k _ { 1 } ( x - 1 ) + k _ { 1 } ( x - 1 ) ^ { 3 } = 0`（结构全对） |
| 002.jpg | `i y _ { 1 } , y _ { 1 } , y _ { 1 } ) = ( x _ { 1 } , x _ { 1 } ) H`（部分结构） |
| 003.jpg | 多行矩阵，输出错误（BTTR 词表无 matrix/cases token，单行架构能力边界） |
| 004.jpg | 多行方程组，输出错误（同上） |

## 7. 重建数据白名单（可选）

`data/processed/*.jsonl` 已随包提供且 SHA 与 `run_meta.json` 一致，直接可用。
如需从 caption 重新生成（会重写同 seed42 的同结果）：

```bash
mkdir -p data/bttr && unzip -q data.zip -d data/bttr   # 需要解压出全部 BMP
python scripts/prepare_data.py
```
