# CogniVerse 数据与评测契约

冻结版本 `crohme-bttr-v1 / latex-v1`。当前 SHA256 为 `d0def5f1d2a0deb8fd87acc35fc94ab7076ac1d914cf49a33fae278b229e04ae`。源、词表、各划分、SFT 和近邻复核各有独立 SHA，见 [冻结指纹](../reports/phase1/dataset_fingerprint.json)。

## 数据来源和划分

- 图片、标签和官方测试边界取自 BTTR `43cabd43a3447ed62900182826325bd8810b9238` 的 `third_party/BTTR/data.zip`。原始 InkML 子包只用于从原始训练样本的顶层 `writer` 注释补充分组，按文件 stem 精确连接。公共来源见 [上游清单](../third_party/README.md)。
- 5,841 个样本可连接到显式 writer 注释。writer ID 按原子语料 namespace 伪名化，未知为 null。无显式 writer 的记录按样本分组。任何同一源 ID、同 canonical PNG SHA 或等尺寸等内容像素 SHA 的内部训练图片先并入相同分组。对跨官方训练和测试的精确冲突保留测试并排除训练图，跨官方测试冲突保留并记账。
- seed 42，按 5 token 的长度区间分层，按组中位数确定区间，大组优先安排。区间取整余量使用单例组校正。最终 7,951 train、884 val，无已知 writer/分组跨界。train25 由 train 按长度分层抽取 1,988 条，保持原 `sample_id` 和 `split=train`。
- 以 32×32 L 灰度图的 8×8 DCT 系数构造 64-bit pHash，按 Hamming ≤4 标记跨主划分候选。4 对 train/val 经逐对视觉复核均为独立书写，具体依据见 [复核决定](../configs/crohme_near_review.json)。`prepare --review 路径 --data-root 新目录` 支持录入 `distinct` 或 `duplicate` 后重建。对于确认重复，保留官方测试或内部 val，记录其余受影响样本的排除决定。
- `photo_dev` 当前为零记录占位；`photo_test` 已于 2026-12-12 导入 490 条（7 人 ×70，`photo_test_0001`…`photo_test_0490`），manifest 为 `data/manifests/photo_test.jsonl`，冻结指纹为 `data/photo_test/fingerprint.json`。主采集使用 490 条清单 `data/photo_test/formulas_490.json`（单行公式），按编号收图后用 `scripts/import_photo_test_490.py` 生成上述产物；Web 标注平台的 120 条目录 `data/photo_test/formulas.json` 保留为单条修补。两者都不修改 CROHME 主 fingerprint。流程见 [490 条清单](photo_test_490.md)、[photo_test 标注说明](photo_test_annotation.md) 与 [纸面照片协议](data/photo_protocol.md)。多行/矩阵只作为单独诊断附录。

## Manifest 和 SFT

JSONL 使用 UTF-8，字段名见 [Sample](../src/cogniverse/common/schemas.py)。图片路径相对 `--data-root`，默认 `data/`。

| 字段 | 含义 |
| --- | --- |
| `sample_id` | 固定来源 ID。官方训练来源前缀为 `crohme_officialtrain_`，内部划分变动无需改 ID。 |
| `source`、`source_id`、`split` | 数据来源、原始 ID、当前划分。 |
| `image_path`、`width`、`height` | canonical PNG 路径与原图像素尺寸。BTTR 灰度 BMP 做一次像素反转，形成白底黑字 PNG，保持尺寸和栅格。 |
| `sha256`、`pixel_sha256`、`phash` | PNG 字节 SHA、带尺寸及色彩模式的解码像素 SHA、感知哈希。 |
| `latex_raw`、`latex_target`、`token_count` | 原始 caption 中标签文本、表面规范化标签、统一 tokenizer 的长度。BTTR 训练应使用 `latex_raw.split()` 匹配上游词表。 |
| `group_id`、`writer_id`、`tags` | 划分分组、匿名书写者、多标签结构标记。识别分数用逐样本配对。 |

`data/manifests/train.jsonl` 和 `val.jsonl` 是 Phase 2 入口，官方测试边界见三个 `test20*.jsonl`。阶段完整性审计命令为 `PYTHONPATH=src envs/cv-eval/.venv/bin/python -m cogniverse.data.audit`。它验证 manifest、PNG 字节及像素、SFT 覆盖和 SHA，另外输出类别与长度统计。所有原始数据本地保留。

LLaMA-Factory 使用本地 `dataset_dir=<项目>/data/sft`、`media_dir=<项目>/data`，从 `dataset_info.json` 读取 `crohme_train`、`crohme_val` 和 `crohme_train25`。ShareGPT JSON 数组包含一个用户图像标记、一条图片路径和一个 assistant 标签。SFT 中只登记这三个数据集。

## 预测与指标

- 统一接口 `FormulaRecognizer` 接收解码后的图像以及 `InferenceOptions`。runner 将预测写成一行一个 `Prediction`，真值由独立的 `score` 步骤按 ID 关联。数据、配置、模型 SHA、执行命令及 GPU 信息随 `run_meta.json` 保存。输出目录按 run 隔离，已有 run 须显式 `--resume` 并通过运行计划一致性验证。文件锁保护正在写入的 run。
- smoke 只允许内部 train、val 和 photo_dev。冻结评测要求完整划分。评估拒绝未知或重复 ID，缺失默认报错，显式 `--fill-missing` 按缺失失败填入评分分母。有最末尾不完整写入时，resume 备份残片并继续。单样本软超时依赖 Linux Python 信号，CUDA 本地调用需返回控制后才能处理，适用于串行 CLI。
- `latex-v1` 支持完整 LaTeX fence 与数学外层定界符，移除数学区无意义空白，保留 control word 分隔、转义符和文本区空白。数字逐字符切分，`\dfrac` 归一为 `\frac`。连续分段、明显解释前缀、空白、未配对花括号及受限宏记失败。保留原始预测。解析规则采用词法约定与 KaTeX 语法检查。
- Norm-EM 和 raw EM 的分母为运行计划的全部样本，失败计错。SER 用逐字符／LaTeX 控制 token 的编辑距离全局求和，再除以总真值 token 数。timeout、推理错误和缺失按空预测计算，其他无效输出保留已抽取的 bounded token。NED 每条以较长 token 序列长度为分母，所有失败按空预测。strict rate 统计格式合规且无外层包装的输出。
- KaTeX 0.19.1 与 Node 22.22.1 随锁文件固定。共享渲染配置使用 strict error、trust=false、throwOnError=true。普通解析错误记失败，KaTeX 未知控制序列单列 unsupported，保留该输出的字符串指标。Render rate 的分母是全部样本，统计可渲染的非空输出。
- 官方结构 ExpRate 使用 SymLG 树标签与关系。当前统一指标中的 Norm-EM 比较词法 token，两者口径在报告中独立。正式时延需单独预热、固定 batch=1，并披露吞吐和 CUDA allocated/reserved。

运行与重建命令见 [README](../README.md)，本地人工图文复核入口、实际退出码和 GPU 实测见 [Phase 1 报告](progress/phase1.md)。
