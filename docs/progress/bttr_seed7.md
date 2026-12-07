# 同伴 BTTR seed7 成果分析与整合

日期 2026-12-07。来源：`bttr_bundle.zip`（SHA
`1f56dae073194053bf5ee11666fb9bafd658ac1c82f9a2250aca951acfd9fbe2`），
解压到隔离目录 `bttr_bundle_extracted/`；原压缩包和解压目录均保留。

## 1. 包内容

| 内容 | 说明 |
| --- | --- |
| `checkpoints/official-seed7/best.ckpt` | 官方 BTTR 代码重训，SHA `1d5a08be…493f03` |
| `run_meta.json` / `curve.jsonl` | seed7、60 epoch、val441、best epoch44 |
| `third_party/BTTR/` | 官方上游 commit `43cabd43…`，零修改 |
| `scripts/` | 训练、评测、单图推理、Otsu 归一化、数据准备 |
| `data/data.zip` | 官方 CROHME 数据 |
| `data/processed/*.jsonl` | 同伴白名单 |
| `data/test_image/001–004.jpg` | 四张实拍样例 |
| `results/official-eval/` | 同伴官方口径评测 JSON/preds |

同伴报告：内部 val441 ExpRate 0.5669；官方 test 2014/2016/2019 为
0.3327/0.3182/0.2961（**外部结果，不是本仓库运行**）。样例 001 的输出：

```text
k _ { 0 } 1 + k _ { 1 } ( x - 1 ) + k _ { 1 } ( x - 1 ) ^ { 3 } = 0
```

## 2. 关键发现

### 2.1 不是我们的极性/checkpoint bug

我方训练/推理张量在 canonical 图上逐元素相等；我方 checkpoint 在干净 val
上 70.02%。同伴模型 val 只有 56.69%，但真实照片更好，说明：

- 我方训练链路本身没有明显的极性/标签/解码错误；
- “CROHME val 高”不等于“真实照片泛化好”；
- 差异更可能来自训练数据/轮数/seed/选模和预处理，而不是某一行代码写反。

### 2.2 预处理的差异

同伴 `bttr_image_norm.py`：

1. 用四边亮度中位数判极性，亮底则反相；
2. 高 >120 且宽/高 ≥3 的单行公式等比缩放到高 100；
3. 全局 Otsu，输出黑底白字。

我方 Web 原来只有灰度反色 +（后来加的）背景归一化 Otsu。两者的尺度和阈值
行为不同；对 001，同伴预处理 + seed7 能复现其 README 输出。

### 2.3 交叉测试

同一张 `0a97d60f…png`：

```text
我方模型 + 我方预处理： ( \lambda + h ) A = 1 A + u A
seed7 + 我方预处理：    ( A + \mu ) A = 1 A + \mu A
seed7 + 同伴预处理：    ( A + \mu ) A = A_A A + \mu A
```

seed7 在两张简单照片上比我们的模型更接近正确公式；第三方照片仍会错。
说明模型本身是主要差异，预处理是第二因素。

## 3. 已完成的整合

- checkpoint 复制到 `checkpoints/bttr/official-seed7/`，附
  `run_meta.json`、`curve.jsonl`、`PROVENANCE.md`。
- 新模型 ID `bttr_seed7`：
  - `configs/bttr_seed7.yaml`，`preprocess: partner`；
  - worker 端口 8014；
  - `MODEL_ORDER`、`app.yaml`、`MODEL_IDS`、worker CLI、API 请求上限（4）同步更新；
  - 前端按 `/models` 自动渲染第四个模型。
- 保留我方 `bttr` 作为 Phase 2 基线，不替换、不改历史结果。
- 复制了 4 张样例图和同伴 eval JSON 作为对照证据。

## 4. 实测

四模型同图 E2E：

```text
[1/1] completed
bttr=ok(368.8ms) bttr_seed7=ok(408.2ms)
qwen3vl_zero=ok(1641.8ms) qwen3vl_lora=ok(1774.0ms)
```

同伴 001 通过 Web 的 `bttr_seed7` 复现（真实浏览器上传 + 只勾选 seed7）：

```text
k_{0}1+k_{1}(x-1)+k_{1}(x-1)^{3}=0
```

截图：`reports/phase4/web-seed7-001.png`；记录：`reports/phase4/web-seed7-001.json`；
可复现脚本：`scripts/check_web_seed7.cjs`。

测试：

```text
全量 Python：55 passed, 2 skipped
Web + VLM config：14 passed
前端：3 passed
四模型 E2E：completed
```

## 5. 使用方式

当前 `127.0.0.1:8110` 四个模型均 `ready`：

```text
bttr          我方 Phase 2 基线
bttr_seed7    同伴 seed7 重训（Web 新模型）
qwen3vl_zero  Qwen 零样本
qwen3vl_lora  Qwen LoRA
```

Windows 转发：

```powershell
ssh -N -L 8110:127.0.0.1:8110 cxh@<服务器地址>
```

浏览器打开 `http://127.0.0.1:8110`，在公式面板勾选 `BTTR（同伴 seed7 重训）`
并上传照片即可。样例图在 `reports/phase4/bttr_seed7_samples/001–004.jpg`。

## 6. 限制

- 同伴官方 test 指标低于我方内部 val（不可直接比较），只作为外部参考；
- seed7 也是单行 BTTR，矩阵/多行公式仍会失败（样例 003/004）；
- 当前只做 Web 对照，没有把 seed7 纳入本仓库统一评测结果表；
- 同伴的预处理是固定规则，不是对所有照片都最优（例如 003 上表现不如我方
  seed7+我方预处理版本）。

## 7. 产物

| 产物 | 路径 |
| --- | --- |
| Checkpoint | `checkpoints/bttr/official-seed7/` |
| 配置 | `configs/bttr_seed7.yaml` |
| 样例图 | `reports/phase4/bttr_seed7_samples/` |
| 外部 eval JSON | `reports/phase4/bttr_seed7_bundle/eval/` |
| 四模型 E2E | `reports/phase4/e2e-four-models.json` |
| ADR | `docs/decisions/011-bttr-seed7-integration.md` |
