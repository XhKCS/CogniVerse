# CogniVerse VLM 切片交付包 — 运行报告（Phase 4: LoRA 微调）

打包日期：2026-12-02 · 打包人：VLM 切片负责人 · 用途：**在队友环境直接运行微调模型并复现评测**
（训练在本包内脚本齐备，但队友侧只需推理+评测即可复现全部结果）

## 1. 包内容

```
RUN_REPORT.md                     本文件
docs/                             5 份 MD：两份评测报告 + 执行规划/微调方案 + 实验日志
model/                            ★ 训练好的 LoRA adapter（outputs/lora_final 原样，138MB）
scripts/                          ★ 全套流水线代码（训练/推理/评测/数据处理/转换/可视化）
prompts/chosen_prompt.txt         ★ 冻结 prompt（零样本与微调共用，改动会使指标不可比）
manifests/*.jsonl.gz              数据划分清单（train 8194 / val 441 / 三个官方 test）
webviz/index.html+data.js+katex/  结果可视化站点（图片需按 §6 在本地重建）
reports/eval_json/                6 份我方口径指标 json（分桶、错例明细）
```

不含：基座模型（8.3GB，按 §2 路径自行放置）、原始图片数据（data.zip 官方冻结包）、训练日志
（按约定未打包，全量数字已写入 `docs/微调评测报告.md`；原始日志在服务器
`/data/liucong/homework/CogniVerse/outputs/*.log`，需要可索取）。

## 2. 环境要求（实测版本，务必对齐大版本）

| 项 | 值 |
|---|---|
| GPU | 单卡即可（实测 A10 24GB；bf16 权重约 8GB + 激活，建议空闲显存 ≥12GB） |
| Python | 3.11 |
| torch | 2.9.1（cu128；CUDA ≥12.8 驱动侧） |
| transformers | **5.17.0**（`Qwen3VLForConditionalGeneration` 所需） |
| peft / trl / datasets | 0.21.0 / 1.14.0 / 5.0.1 |
| Pillow / numpy | 12.3.0 / 2.4.6 |
| node（仅渲染率检查） | ≥22.x + KaTeX（我方用 0.19.1；`npm i katex@0.19.1`） |

模型路径约定：基座放 `models/Qwen3-VL-4B-Instruct/`（revision `ebb281ec70b05090aa6165b016eac8ec08e71b17`，
与团队锁定一致），adapter 即本包 `model/`。脚本默认相对仓库根解析路径，可用 `--model/--adapter` 覆盖。

## 3. 直接运行（推理 + 评测）

```bash
PY=<你的python>; B=<本包解压路径>; cd <CogniVerse工作目录>
# 3.1 数据：从官方 data.zip 生成处理清单（若 manifests/*.jsonl.gz 可直接用则跳过）
$PY scripts/prepare_data.py            # 产出 data/processed/{train,val,test_20*}.jsonl（seed 42）

# 3.2 零样本（可选对照组）
$PY scripts/infer.py --data data/processed/test_2019.jsonl \
  --out outputs/preds_zeroshot/test_2019.jsonl \
  --prompt-file prompts/chosen_prompt.txt --batch 8

# 3.3 ★ 微调模型推理（挂 adapter，与零样本唯一差异就是 --adapter）
$PY scripts/infer.py --data data/processed/test_2019.jsonl \
  --out outputs/preds_finetuned/test_2019.jsonl \
  --adapter model --prompt-file prompts/chosen_prompt.txt --batch 8

# 3.4 评测（规范化 ExpRate / 编辑距离 / 分桶 / KaTeX 渲染率）
$PY scripts/evaluate.py --preds outputs/preds_finetuned/test_2019.jsonl \
  --out outputs/eval_finetuned_test_2019.json

# 3.5 转团队 Prediction schema（喂队友的统一评测/看板）
$PY scripts/to_team_preds.py --preds outputs/preds_finetuned/test_2019.jsonl \
  --model-id qwen3vl_lora --run-id ft_2019 --out outputs/team_preds/ft_test_2019.jsonl
```

**与团队统一 runner 的兼容**：`scripts/infer.py` 的输出 schema 与 `Prediction` 已对齐
（`to_team_preds.py` 转换即可）；团队侧 `runner run --model qwen3vl_lora --adapter <本包 model/>`
的接入点在 phase6.md 已规划，adapter 可直接被 `PeftModel.from_pretrained(base, path)` 加载。

### 性能必读（不patch会慢 30 倍）
`infer.py::patch_vision_patch_embed()` 会在建模后自动把 Qwen3-VL vision 的
`Conv3d(k=s=(2,16,16))` 等价替换为 `F.linear`（cuDNN 在 A10 上对该形状算法选择病理，
单图 2.19s→0.1ms，bf16 数值等阶）。**若团队自己的推理入口不用 infer.py，请同样打这个 patch**。

## 4. 预期结果（我方全量实测，A10 单卡，greedy 解码）

| 测试集 | n | ExpRate(N1~N9) | Norm-EM(团队 latex-v1) | ≤1-token | 编辑距离 | 渲染率 |
|---|---|---|---|---|---|---|
| CROHME-2014 | 986 | 66.1% | 66.0% | 78.1% | 1.51 | 99.9% |
| CROHME-2016 | 1147 | 60.7% | 60.6% | 73.4% | 1.35 | 99.8% |
| CROHME-2019 | 1199 | 59.0% | 59.0% | 72.7% | 1.43 | 99.9% |
| 合计 | 3332 | **61.7%** | **61.6%** | 74.6% | 1.42 | 99.9% |

对照组零样本：56.8% / 51.2% / 70.8% / 1.69 / 98.9%（Δ = +4.9pp / +10.4pp）。
团队 runner `score` 已独立复核过同一批 preds：Norm-EM 6/6 完全一致（见 `docs/` 与 §7）。
吞吐参考：A10 单卡 batch=8 greedy，3332 条全量推理在 1 小时量级（本次两会话并行实际观测）。确定性：`do_sample=False`，同环境应逐 token 复现。

## 5. 如需复现训练（本包脚本齐备，仅作记录/重跑）

```bash
CUDA_VISIBLE_DEVICES=0 $PY scripts/train_lora.py \
  --prompt-file prompts/chosen_prompt.txt \
  --bs 8 --accum 4 --max-len 512 --epochs 3 --lr 1e-4 --lora-r 16
# 8194 样本 × 3 epoch = 771 step，A10 单卡实测 75 分钟，bf16+gradient checkpointing ~15GB
```
超参/冻结策略与产物对应关系详见 `docs/微调评测报告.md` §2；checkpoint 按 val441 ExpRate 选优，
入选 epoch3（76.9%）。**重训不必替换本包 adapter**——除非发现数值差异，默认以 `model/` 为准。

## 6. webviz 使用
```bash
cd webviz && python3 -m http.server 8123 --bind 127.0.0.1   # 浏览器开 http://127.0.0.1:8123
```
本包含完整汇总与逐样本 LaTeX 文本（data.js），**缺 3332 张手写图 PNG**（体积原因未打包，
页内公式为 KaTeX 渲染、不受影响；图片位会留白）。要完整体验：在有 data.zip 的机器上跑
`python scripts/build_webviz.py` 即可本地重建全部图片（依赖 §2 环境 + 本包脚本）。

## 7. 溯源与校验

- adapter 校验：`sha256sum model/adapter_model.safetensors` → 记录于
  `results/runs/finetuned_*/run_meta.json`（服务器路径，快照可索取），训练代码 `scripts/train_lora.py`
  （r=16/alpha=32/dropout=0.05，仅 language_model 注入，开训断言可训参数=LoRA 33.0M）。
- 数据契约：manifest 重建自官方 `data.zip`（SHA `e6404e6a…` 与团队冻结 `archive_sha256` 一致）；
  `scripts/build_team_manifests.py` 逐字段复刻团队 prepare.py，团队 `frozen_manifest` 校验通过。
- 双口径指标均已复核：我方 N1~N9（scripts/evaluate.py）与团队 latex-v1（runner score）同表报告，
  对外比较 BTTR/Phase3 请用**团队口径列**。
- 服务器全量原件：`/data/liucong/homework/CogniVerse/`（preds 明文、results/runs、训练日志、
  lora_run 优化器态）——队友需要任何原件按此路径找我要。

## 8. 已知边界
- 时延数字本包未测（契约要求 batch=1 预热重测；我方 batch=8 仅供吞吐参考）。
- photo_test（真实纸面照片）属队友采集范围，未跑；本包模型可直接用于
  `infer.py --data <照片jsonl>`（图片自动灰转白底，见 `load_image`）。
- 2019 的 frac/deep 桶相对零样本微跌（-0.3/-1.5pp），属训练分布收敛副作用，已在报告 §3 说明。

## 9. 包校验
- `model/adapter_model.safetensors` SHA256 = `cff9e863f8f386f540938781e06d60e0153db2b2a464eceae4d14ccfedf441e4`
  （与 results/runs/finetuned_*/run_meta.json 记录一致，打包时已核验）
- 收件后先跑 `sha256sum model/adapter_model.safetensors` 再开始使用。
