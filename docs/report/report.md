# CogniVerse：手写数学公式识别与 LaTeX 转写技术报告

> 课程：深度学习基础课程大作业  
> 选题：CogniVerse — 手写公式照片整理成可编辑笔记  
> 小组：第2组  
> 成员：曹晓晗、刘聪、吕东南、马云霄、樊宇彤、谢秉书、黄子琰 
> 版本：Markdown 初稿 v1.4（2026-12-14，补充 E2-B 210 条实拍）
> 说明：本文件是技术报告的 Markdown 源稿；Word/PDF 版待后续排版生成。报告中的 `TBD`、`NOT_RUN`、`BLOCKED` 均表示尚未获得真实结果，不是预期值。

## 摘要

CogniVerse 面向学生、教师和助教的手写数学公式录入场景：用户上传单张公式图像，系统输出可编辑、可渲染的 LaTeX，并允许在本地 Markdown 笔记中校对、插入和导出。项目完成三条技术路线：重新训练的 BTTR 专用模型、Qwen3-VL-4B-Instruct 零样本、以及同一 Qwen3-VL 基座的 LoRA SFT adapter；三条路线在统一的 CROHME test2014/2016/2019 和独立纸面实拍集上使用同一套 manifest、预测格式和评分器。

在冻结协议下，官方 test 3,332 条的规范化精确匹配（Norm-EM）为：BTTR **28.57%**、Qwen 零样本 **52.31%**、LoRA **62.15%**；配对 bootstrap 显示 LoRA 相对零样本 +9.84 pp（95% CI [8.40, 11.44]）。官方 SymLG 结构 ExpRate（gold-LaTeX 口径，结构 + 符号类别）为 **29.09% / 60.52% / 63.79%**；所有 Norm-EM 正确样本也都 SymLG 正确，官方率更高来自写法不同但符号图相同的格式项，不是符号识别提升。在 490 张受控纸面实拍上，三者为 **16.73% / 62.45% / 83.67%**；但该实拍集的 490 条公式全部取自训练公式分布，且 **459/490** 的标签出现在同伴 adapter 训练 manifest 中，因此 83.67% 不能当作“未见公式泛化”的干净结论。项目另外生成了 210 条来自官方 test、排除 adapter 与本仓库训练池的 test-only 公式清单；2026-12-14 导入照片并完成 E2-B，M1/M2/M3 Norm-EM 为 **17.62% / 60.00% / 73.33%**。M3 比 E2 的 83.67% 低 10.34 pp，说明 E2 的高分有一部分来自公式熟悉度；但 M3 仍比 M2 高 13.33 pp，LoRA 的增益不全是“见过公式”。

在 200 条结构分层 test2019 子集上完成 E5 合成退化（clean + 轻/重模糊、轻/重旋转、轻/重亮度-阴影，三模型各 200 条 × 7 条件）：BTTR 重模糊从 25.5% 跌到 **3.5%**、重亮度/阴影跌到 **6.5%**，但旋转和轻退化基本不变；Qwen 零样本在全条件为 **53.0%–57.0%**、LoRA 为 **64.0%–68.0%**，所有配对 CI 含 0。该结果说明专用模型对“笔画被抹平/背景变灰”高度敏感，而通用 VLM 路线更稳健；E5 是重复测量，不是新的独立测试集。

E3 对 E1/E2 冻结预测做了结构/长度分组：E1 中 integral_sum、subscript、nested 最低，长公式（≥20 token）M1/M2/M3 为 9.12%/38.39%/52.21%；E2 中 M3 在 7 位 writer 上为 75.7%–95.7%。固定 seed 抽取 104 条，reviewer1 已完成 **104/104 单人复核**；70 条错误样本的人工标签以 substitution 58、structure 30、extra 27 为主，自动标签完全一致 55/70；5 条 M2 零样本样本被人工判为仅花括号/布局差异。第二 reviewer 与双人仲裁仍待补，E3 因此不声称“双人人工复核完成”。

项目还实现了本地 Web 工作台：FastAPI + SQLite + React/TypeScript/Vite + KaTeX，支持真实四模型（BTTR、BTTR seed7 附录、Qwen 零样本、Qwen LoRA）同图对比、多区域裁剪/缩放、Markdown 笔记、公式/图片/表格/代码块插入、编辑与导出、实验看板和实拍标注；服务仅绑定 localhost，通过 SSH 端口转发使用。报告同时明确规范化 EM 与官方结构 ExpRate 的区别、预训练污染不确定性、外部 adapter 的训练划分差异和真实照片范围；E1 已补官方 SymLG 结构 ExpRate（gold-LaTeX 口径），E2-B 已完成（210 条训练公式不相交实拍），E4 正式实验仍未完成（E4 仅完成探索性 25% smoke）；E3 自动分组与 reviewer1 单人复核已完成，双人复核待补；E5 合成退化已按 200×7 协议完成。

**关键词：** 手写数学表达式识别；LaTeX；BTTR；Qwen3-VL；LoRA；CROHME；真实照片评测；Web 应用

## 目录

1. 背景与意义  
2. 现有产品调研  
3. 相关工作  
4. 数据：CROHME、490 条实拍与 210 条 test-only 实拍
5. 方法：BTTR、零样本 VLM 与 LoRA  
6. 实验协议与指标  
7. 主结果  
8. 消融、鲁棒性与未完成实验  
9. 失败分析  
10. 系统实现：Web 工作台  
11. 讨论、局限与展望  
12. 结论  
参考文献  
附录 A：复现与产物索引  
附录 B：课程交付物与验收状态

## 1. 背景与意义

### 1.1 场景与用户

数学笔记、作业、讲义和批改中存在大量二维结构：分式、根号、上下标、求和/积分上下限、嵌套括号。把这些内容录入电子文档时，用户往往需要在公式编辑器里逐层点击，或在 LaTeX 与纸面之间来回切换。CogniVerse 的目标是把“拍一张公式照片 → 得到可编辑 LaTeX → 校对后放进笔记”压缩为一条本地工作流。

| 用户 | 典型任务 | 价值 |
| --- | --- | --- |
| 学生 | 把课堂笔记、作业中的公式录入 Markdown/LaTeX | 减少逐符号录入 |
| 教师/助教 | 把纸面题目、解答转为讲义或答案 | 快速校对、复制和复用 |
| 实验人员 | 同一张图运行多个模型 | 观察专用模型与通用 VLM 的差异 |
| 课程评审 | 现场体验与复现实验 | 检查真实模型、数据和结果 |

### 1.2 任务定义与边界

输入是一张**单个手写数学表达式**图像；输出是保留原始符号和二维结构的 LaTeX 序列。系统不做数学求解、化简、纠错、印刷体整页 OCR、自动版面分析或整页公式检测；Web 端允许用户手动框选多个区域，每个区域仍按单公式处理。应用中的用户编辑不写回模型预测，人工修订不计入模型精度。

### 1.3 研究问题

| RQ | 问题 | 本项目证据 |
| --- | --- | --- |
| RQ1 | 专用 BTTR 与通用 VLM 的效果和成本差异？ | E1 官方 test；E2 实拍；时延/显存 |
| RQ2 | 同一 Qwen3-VL 的 LoRA 是否优于零样本？ | E1、E2 配对比较与 bootstrap |
| RQ3 | 微调收益与数据规模/复杂度关系？ | E4 探索性 25% smoke PASS；正式 25% 未跑，无受控 25 vs 100；hard-case 仅计划 |
| RQ4 | 真实照片和图像退化下是否稳健？ | E2 490 张实拍；E5 200 条 × 7 个合成退化条件 |

### 1.4 与课程交付物的对应

课程 PDF 要求三项交付：技术报告、PPT + 10 分钟课堂汇报、APP/网页；技术报告需覆盖选题背景与意义、现有产品调研、传统深度学习路线、基于 VLM/LLM/Agent 的路线和效果评测。

| 课程要求 | 本项目对应 | 状态 |
| --- | --- | --- |
| 选题背景与意义 | 第 1 节 | 完成 |
| 现有产品调研 | 第 2 节（Mathpix、MyScript、OneNote 等） | 完成（官方文档核查，未实测精度） |
| 传统深度学习路线 | 第 5.1 节 BTTR；第 7 节结果 | 完成真实训练与评测 |
| VLM/LLM/Agent 路线 | 第 5.2–5.3 节零样本与 LoRA；未使用 Agent | 完成 VLM 两条路线 |
| 效果评测 | 第 6–9 节；E1/E2/E3/E5 | 完成主实验、E2-B、E5 和 E3 单人复核；E3 双人/E4 正式实验未完成（E4 smoke 已过） |
| PPT + 10 分钟汇报 | 待制作 | `NOT_RUN`（本报告不冒充已生成） |
| APP/网页 | 第 10 节；本地 Web 工作台 | 完成真实模型联调 |

## 2. 现有产品调研

调研日期：2026-11-30。以下只依据产品官方文档核查功能边界；**没有**在统一数据协议下实测其准确率、离线能力或价格，因此不把它们当作实验对照组。

| 产品 | 手写输入与输出 | 运行方式 | 对本项目的启发与限制 |
| --- | --- | --- | --- |
| Mathpix Snip | 官方文档支持拍照、截图和现场手写；可复制 LaTeX，也支持可编辑文档导出 | Web、桌面和移动客户端，云端 OCR 流程为主；离线识别待核实 | 最接近“纸面公式 → LaTeX”的目标；但官网没有固定数据协议下的多模型并列实验，离线/本地隐私边界也需核实。 |
| MyScript Notes（原 Nebo） | 用触控笔在笔记中书写、选中并转换为数学对象，可复制 LaTeX | iOS/Android 笔记应用，可同步；纸面照片识别未核实 | 借鉴“识别结果放回笔记、可选中编辑”的交互；其核心是数字笔迹，不是相机照片。 |
| Microsoft OneNote / Office Ink to Math | 从数字笔/触控手写生成可编辑 Office 公式；纯 LaTeX 导出需核查 | Windows/Office 客户端工作流 | 借鉴书写与转换结果的校对体验；纸面照片上传、纯文本 LaTeX 导出不是其明确承诺。 |
| HTN（课程链接的上游项目） | 将手写证明/笔记转换为整理后的 LaTeX 和讲义，偏 3D 教室场景 | 上游 GitHub 项目 | 提供产品场景参考；CogniVerse 聚焦无需账号的本地单公式录入和多模型对比。 |

调研结论：

1. 现有产品普遍强调“识别 + 可编辑 + 导出”，但公开文档很少给出固定 CROHME 协议下的三模型对比；课程项目需要自己建立可追踪的评测。
2. 手写笔迹输入（MyScript、OneNote）与相机照片输入（Mathpix、CogniVerse）是不同问题；真实照片存在光照、透视、纸张、笔画粗细和背景干扰。
3. 本地 Web、无需账号、可查看原始输出和 revision，是课程场景的合理工程取舍；代价是单用户、无认证、不能公网暴露。
4. 产品调研不能替代模型实验；本项目仍以真实 predictions 和冻结 manifest 报告结果。

## 3. 相关工作

### 3.1 手写数学表达式识别与 BTTR

手写数学表达式识别（HMER）通常采用 CNN/Transformer 编码器把图像编码为特征序列，再用序列解码器输出 LaTeX token；难点在于二维结构、上下标附着、长序列和书写风格差异。BTTR（Bidirectional Transformer）在 ICDAR 2021 提出用共享 Transformer 解码器同时学习从左到右（L2R）和从右到左（R2L）两个方向，并在推理时对两个方向的 beam 候选做交叉评分。本项目直接复用其官方实现，而不是用自实现替代原基线，详见第 5.1 节。

CROHME 系列竞赛提供了手写数学表达式的训练与测试数据。课程使用 BTTR 仓库预处理后的离线图像版本；不同年份的测试集规模和书写分布不同，因此本报告分 test2014/2016/2019 报告，并额外采集真实纸面照片。

### 3.2 通用视觉语言模型与 Qwen3-VL

Qwen3-VL 是支持图像输入和可变视觉 token 数的通用视觉语言模型。与专用 HMER 模型相比，它没有针对 CROHME 结构做专门解码约束，但具备较强的通用视觉和语言先验。本项目锁定 `Qwen/Qwen3-VL-4B-Instruct` revision `ebb281ec70b05090aa6165b016eac8ec08e71b17`，使用固定指令、greedy 解码和统一图像预算，分别做零样本和 LoRA SFT。

需要注意：通用 VLM 的预训练语料可能包含数学、LaTeX 或公开公式数据，无法完全排除预训练污染；本报告的零样本结果只说明“在本项目冻结推理协议下的表现”，不等价于“模型从未见过任何相关数据”。

### 3.3 Uni-MuMER 等近期工作

Uni-MuMER（NeurIPS 2025）用树结构推理、易错符号学习和符号计数对 VLM 做微调，强调结构关系和近形符号错误。本项目没有使用其数据或权重，只在错误分类上借鉴“结构/近形符号/符号计数”的分析视角；主实验仍是同一 Qwen3-VL 基座的零样本与 LoRA 对照。这样可以把课程项目控制在可复现、可解释的范围内，而不把外部大模型结果混入主表。

### 3.4 本项目的差异

- 复用 BTTR 官方网络、双向损失和 beam search，只做 Lightning 2/单卡兼容层；
- 零样本与 LoRA 使用同一 base revision、processor、P6 prompt、图像预算和 greedy 解码；
- 官方 test、490 条实拍和 210 条 test-only 清单分开报告，失败不剔除；
- 同时交付可运行的本地 Web 工作台，而不是只做离线实验；
- 明确区分项目 Norm-EM 与官方结构 ExpRate，不宣称 SOTA 或论文复现精度。

## 4. 数据：CROHME、490 条实拍与 210 条 test-only 实拍

### 4.1 CROHME/BTTR 数据

项目从 BTTR 官方 `data.zip` 构建 canonical manifest。数据审计记录：

| 项目 | 值 |
| --- | --- |
| archive SHA-256 | `e6404e6ae6db7d7d93a10c75f1edc3e6d81bda100f42a0a67a3944a0965a05ce` |
| dataset fingerprint | `d0def5f1d2a0deb8fd87acc35fc94ab7076ac1d914cf49a33fae278b229e04ae` |
| 检查图片数 | 12,167 |
| 内部 train / val | 7,951 / 884 |
| test2014 / 2016 / 2019 | 986 / 1,147 / 1,199 |
| train25 | 1,988（未被主实验使用） |
| 已知 writer 数 | train 294 / val 39（按顶层 writer 注释；未知 writer 按样本分组） |
| 近重复候选 | 4 对，逐对人工复核为不同书写；无精确冲突 |
| 训练/验证标签 OOV | 0（BTTR 110 词表 + PAD/SOS/EOS = 113） |

内部 train/val 按 writer/group 做不相交划分，官方三个 test 完整保留，不参与训练、选模、prompt、阈值或预处理校准。canonical PNG 为白底黑字；BTTR 训练/推理前统一反相为黑底亮笔画，并用 bool mask 标记 padding。超过上游 320k 像素阈值的两张图被显式保留，没有静默丢弃。

![标签长度分布](../../reports/label_lengths.svg)

![标签结构分布](../../reports/label_structures.svg)

### 4.2 490 条实拍 photo_test

2026-12-12 导入 490 张真实手写照片，7 位成员各 70 张，7 个类别各 70 条；照片按 `1.png`…`490.png` 编号，导入时统一 EXIF 方向、RGB、canonical PNG，不裁剪、不统一缩放、不做全局二值化。

| 项目 | 值 |
| --- | --- |
| manifest | `data/manifests/photo_test.jsonl`，490 行 |
| manifest SHA-256 | `84861f986a879c91dc6ada2b0960f948acdd852c4d1aa3f2deb89df816f5f1d8` |
| 成员 | member1–member7，各 70 |
| 公式来源 | CROHME 官方 train 的 490 个唯一结构 shape；单行、BTTR 词表内 |
| 图片尺寸 | 160×78 至 2594×951；少量长条裁切 |
| 重复/空白 | 无完全重复、无空白图、无 pHash≤4 近似重复对 |

**重要限制：** 490 条公式全部来自训练公式分布；其中 **459/490（93.67%）** 的标签出现在同伴 adapter 的 train manifest 中，490/490 都在官方 train 池内。它衡量的是“训练公式分布内的受控照片识别”，不是“未见公式泛化”。详见 [E2 结果报告](e2_photo_test_results.md) 第 8.1 节。

### 4.3 210 条 test-only 实拍（E2-B）

为回答“未见公式上的照片识别”，项目另外生成了 210 条 test-only 清单：

| 项目 | 值 |
| --- | --- |
| 来源 | 官方 test2014/2016/2019 标签，仅用标签，不用官方 test 图片 |
| 排除 | adapter train/val/dev_prompt、本仓库 train/val、当前 490 条公式 |
| 结构过滤 | 多行/矩阵（`\begin`、`\end`、`matrix`、`cases`、`array`、`aligned`、`multline`、`substack`、`\\`、`\cr` 等） |
| 其他过滤 | BTTR 词表外 token、6–35 token、解析失败、无变量、小数/逗号、省略号、不完整积分、畸形 `\frac`、人工 blocklist |
| 去重 | 结构 shape（含单 token 花括号归一化） |
| 平衡 | 7 人 ×30；7 类 ×30 |
| 校验 | 210/210 KaTeX 可渲染；与 adapter train/val/dev、本仓库 train/val、当前 490 条标签重叠均为 0 |
| 照片导入 | **完成**：2026-12-14 导入 210 张，7 人 ×30；独立 data root |
| 图片审计 | 210/210 可解码、canonical PNG、无重复；与原 490 条无图片内容重复 |
| 模型评测 | **完成**：M1 17.62%、M2 60.00%、M3 73.33%；见 §7.5 |

照片导入到独立 data root `data/photo_test/testonly_210/data_root/`，逻辑 split
仍为 `photo_test`，因此复用现有 runner/scorer，同时不修改原 490 条的 manifest、
fingerprint 或图片。manifest SHA-256 为
`ea48768c0edd10e0294bd5f7c7e3f913e739b7ae098004fe8550506bcacd05c4`；原 490 条
manifest SHA-256 仍为 `84861f98…f5f1d8`。审计证据见
[photo_test_210_import.json](../../reports/phase5/photo_test_210_import.json)。

人工视觉抽检覆盖全部 210 张：未发现空白/不可读图片；发现 1 条疑似“照片写法与
冻结 gold 不一致”（`photo_test_210_0112`：gold 为
`\lim_{\gamma\to\infty}w=0`，照片下标更像 `r`）。按测试冻结原则不修改图片、
标签或样本，也不据此调参；该观察见
[photo_test_210_visual_qa.json](../../reports/phase5/photo_test_210_visual_qa.json)。

产物：[Markdown](../photo_test_testonly_210.md) / [PDF](../photo_test_testonly_210.pdf) / [JSON](../../data/photo_test/testonly_210/formulas.json) / [QA](../../reports/phase5/photo_test_testonly_210_qa.json)。

## 5. 方法

### 5.1 M1：BTTR 专用模型

#### 5.1.1 架构

BTTR 上游 commit `43cabd43a3447ed62900182826325bd8810b9238`，本项目保留其网络与损失，只新增 manifest 数据层、Lightning 2 子类和训练入口。

| 组件 | 配置 |
| --- | --- |
| 编码器 | DenseNet-B：growth rate 24，3 个 dense block，每 block 16 层，bottleneck，dropout 0.2 |
| 入口 | 1→48 通道，7×7 conv stride 2，BN/ReLU，2×2 maxpool |
| 过渡层 | 1×1 conv + BN/ReLU + 2×2 average pool，通道减半 |
| 编码输出 | 684 通道，1×1 conv 投影到 256，LayerNorm；二维正弦位置编码 |
| 解码器 | 3 层 TransformerDecoderLayer，8 头，FFN 1024，dropout 0.3 |
| 词表 | 110 公式 token + PAD/SOS/EOS = 113 |
| 参数量 | 6,375,425 |
| 解码 | beam 10、max_len 200、alpha 1.0；双向候选交叉评分 |

#### 5.1.2 双向训练

一个样本同时构造 L2R 和 R2L 两个监督序列：L2R 为 `SOS + tokens → tokens + EOS`；R2L 反转 token 并交换 SOS/EOS 语义。编码器只编码一次图像，特征在 batch 维复制为 `[2b, ...]`，共享解码器对两个方向计算交叉熵，忽略 PAD。因此编码器由两个方向共享，一个样本贡献两个监督信号。

#### 5.1.3 双向 beam search

推理时分别执行 L2R/R2L beam search；每个完成假设用另一方向做 teacher-forced 交叉熵，取负作为附加分数；合并 `2 × beam` 个候选，按 `score / len(seq)^alpha` 选最优。上游实现一次只接受一张图，因此本项目逐样本解码。

#### 5.1.4 训练 recipe 与复现

| 项目 | 本项目设置 |
| --- | --- |
| 损失/优化器 | 复用上游 cross entropy；Adadelta lr=1.0，eps=1e-6，weight decay=1e-4 |
| 调度 | ReduceLROnPlateau，监控内部 `val_norm_em`；每 2 epoch 验证 |
| 单卡映射 | micro-batch ≤8，梯度累积 4，有效 batch 约 30.5（接近上游 4×8）；FP32 |
| 训练规模 | 30 epoch，7,830 optimizer updates，8,522 s（2 h 22 min，A100 80GB） |
| 选模 | best epoch 25；val Norm-EM **69.00%**（beam 3/120）；最终复评 **70.02%**（beam 10/200） |
| checkpoint | `best-025-006786.ckpt`，SHA-256 `ef8987deee0873e2e881325042bb5e3793becdb07c7ea81a23a04160f3b1f70d` |

![BTTR 正式训练曲线](../../reports/phase2/bttr_formal_curve.png)

![BTTR 内部 val 示例](../../reports/phase2/bttr_formal_examples.png)

**边界说明：** 这是 30 epoch 的课程复现，不是上游 300 epoch 四卡训练的论文复现；不宣称达到论文精度。官方 test 和 photo_test 未参与训练/选模。

### 5.2 M2：Qwen3-VL-4B-Instruct 零样本

| 项目 | 值 |
| --- | --- |
| base | `Qwen/Qwen3-VL-4B-Instruct`，revision `ebb281ec70b05090aa6165b016eac8ec08e71b17` |
| prompt | P6：固定英文转写指令；不求解、不化简、不纠正、不解释；只返回 LaTeX |
| 解码 | greedy，`do_sample=false`，`max_new_tokens=256`，`use_model_defaults=false` |
| 精度/注意力 | BF16，SDPA |
| 图像 | LlamaFactory `qwen3_vl` regularizer；`image_min_pixels=65536`，`image_max_pixels=262144`，保持长宽比 |
| 运行范围 | 内部 val、官方 test、photo_test；不提供 few-shot、OCR 或规则纠错 |

内部 val 884 的 P6 + 65536 结果为 Norm-EM **54.52%**、Raw EM 6.56%、render 99.77%、p50 534 ms；历史 P4 + 1024 的 v2 重评分为 55.43%。两者不是单变量对照，不能把差异简单归因于 prompt。

### 5.3 M3：同一 Qwen3-VL 的 LoRA SFT

M3 是组内同伴交付的 adapter，本项目没有自己重新训练；本仓库只做接入、加载、冻结评测和 Web 集成。其训练细节如下：

| 项目 | 值 |
| --- | --- |
| 方法 | PEFT LoRA，只注入 language_model 的 q/k/v/o/gate/up/down_proj；ViT 与 merger 冻结 |
| 规模 | r=16，alpha=32，dropout=0.05；33.03M 可训练参数（约 0.77%），504 个 LoRA 张量 |
| 数据 | CROHME train 8,835 → 8,194 train / 441 val / 200 prompt-dev（seed 42，随机图像级划分） |
| prompt | 与零样本相同的 P6 |
| 训练 | 3 epoch，771 step；AdamW，lr 1e-4，cosine，warmup 3%；有效 batch 32；BF16 + gradient checkpointing + SDPA |
| 硬件/时长 | 单卡 A10 24GB，约 75–79 分钟 |
| 选模 | val441 ExpRate；epoch 3 为 76.9%（epoch 2 eval_loss 更低但 ExpRate 略低） |
| adapter SHA-256 | `cff9e863f8f386f540938781e06d60e0153db2b2a464eceae4d14ccfedf441e4` |

**重要 provenance：** 该 adapter 的训练划分不是本仓库 Phase 1 的 7,951/884；本仓库 val884 中 827/884 在它的训练池，因此不能用 val884 评价 M3。官方 test 图像未参与训练，E1 可以使用，但必须标注“同伴外部 adapter”；E2 的 490 条训练公式重叠也必须披露。

### 5.4 为什么不使用 Agent

课程允许 VLM/LLM/Agent 路线。本项目选择 VLM 零样本与 LoRA 两条路线，没有引入 Agent 或多步工具调用，原因是：任务是单图、单公式、端到端转写，增加 OCR/检索/Agent 会引入新的误差源和不可控成本；课程周期内优先保证三条路线的真实可复现和统一评测。未来可以研究“检测 + 结构校验 + Agent 复核”，但不属于本次已实现结果。

## 6. 实验协议与指标

### 6.1 实验矩阵

| ID | 内容 | 状态 |
| --- | --- | --- |
| E1 | M1/M2/M3 官方 test2014/2016/2019，3,332 条/模型 | 完成（9/9 run） |
| E1-AUX | 同伴 BTTR seed7 官方 test 附录 | 完成（31.45%） |
| E2 | M1/M2/M3 490 条真实照片 | 完成 |
| E2-AUX | seed7 490 条照片附录 | 完成（6.33%） |
| E2-B | 210 条训练公式不相交照片 | 完成：导入+审计+三模型评测（M1 17.62/M2 60.00/M3 73.33） |
| E3 | 结构/长度分组与失败案例 | 自动分组+reviewer1 单人复核 104/104 完成；双人复核待补 |
| E4 | 探索性 25% LoRA + M3 参考 | 25% smoke PASS；正式训练/评测未启动 |
| E5 | 合成退化鲁棒性 | 完成（200×7，见 §8.1） |

E1/E2 配置在启动前冻结；没有根据 test 结果调 prompt、阈值、预处理或 decode。失败样本保留在分母中并计错，不筛除、不修补。

### 6.2 指标定义

| 指标 | 定义 | 方向/用途 |
| --- | --- | --- |
| **Norm-EM** | 去掉外层 `$`、空白、`\dfrac` 等格式差异后，预测 token 序列与 gold 完全一致的比例 | 主指标，越高越好 |
| **Raw EM** | 原始输出字符串与 gold 原始字符串逐字符相同 | 主要看格式合规；对空白/`$` 敏感 |
| **SER** | `Σ Levenshtein(pred_tokens, gold_tokens) / Σ len(gold_tokens)` | 部分正确诊断，越低越好；可 >100% |
| **NED** | 逐样本编辑距离 / 较长序列长度，再平均 | 每样本等权，越低越好 |
| **Render rate** | KaTeX 0.19.1 可渲染的非空预测比例 | 输出合法性，不是准确率 |
| **Failure rate** | status 非 `ok`（invalid/timeout/error/TRUNCATED）的比例 | 失败计错 |
| **SymLG ExpRate** | 官方 SymLG 符号图（节点 + 空间关系边）与 gold 完全一致的比例 | 官方结构口径；单独报告，不与 Norm-EM 混表 |
| **p50/p95** | 单卡 batch=1 推理时延的中位数/95 分位 | 成本，不含 Web 网络 |

Raw EM 不能跨 split 直接比较：CROHME gold `latex_raw` 是空格分隔 token，模型输出通常是紧凑 LaTeX，因此 E1 的 Qwen/BTTR Raw EM 会被格式压低；E2 的 gold 是 canonical 紧凑串，Raw EM 与 Norm-EM 更接近。报告主表以 Norm-EM 为准；官方 SymLG ExpRate 作为独立第二口径单列。

### 6.3 规范化层 A 与层 B

- **层 A（`latex-v2-strict`，正式主表）**：只合并严格命令别名：`\le`→`\leq`、`\ge`→`\geq`、`\ne`→`\neq`、`\to`→`\rightarrow`、`\lt`→`<`、`\gt`→`>`。这里 `\le` 是 ≤，**不是**严格小于；`\lt` 才是 `<`。
- **层 B（广义结构诊断，非严格等价）**：层 A + 去掉 `\left/\right` + 只折叠单 token 花括号（`q_{t}`/`q_t`、`x^{2}`/`x^2`）；**不合并** `\ldots` 与 `\cdots`（低省略号 vs 居中省略号，是不同命令/字形）。层 B 不进入主表。

当前全部评分已按层 A 重跑，v1 旧评分保留在 `scored-v1/`。

### 6.4 官方 SymLG 结构 ExpRate

本项目的主表指标是**词法规范化精确匹配 Norm-EM**；它不等于 CROHME 官方的符号标签图（SymLG）结构 ExpRate。为了补上后者，本阶段使用缓存中的官方工具链，对 E1 的**冻结预测**重新做了一次纯评测，不重新推理：

1. 官方 `convert2symLG/tex2symlg` 把 gold LaTeX 与预测 LaTeX 转成 SymLG；
2. 官方 LgEval `evaluate` 比较预测 SymLG 与 gold SymLG；
3. 取 LgEval `FILES / Structure + Classes (*Final)` 作为**官方 SymLG ExpRate**，`FILES / Structure` 单独作为**仅结构率**（忽略符号类别）。

关键口径与限制：

- **gold 来源**：BTTR 数据包只有 CROHME 的 `caption.txt`，没有测试 InkML/LG。因此 gold SymLG 由官方 caption LaTeX 经官方转换器生成；这是 CROHME 2019 Task 2 的 **gold-LaTeX SymLG 协议**，不是从 InkML 独立重建真值图。若要求 InkML 派生真值图，需要额外的官方 test InkML/LG 归档。
- **token 保持**：gold 和预测都按共享 tokenizer 重排为“token 间一个空格”，使 `6 4 6` 保持 3 个符号节点，避免 Pandoc 把紧凑的 `646` 当成一个节点；该步骤只插入分隔符，不改变符号或结构。预测使用模型的 `raw_output`，不使用会合并相邻符号的 `latex_pred`。
- **失败策略**：`status != ok` 或 `tex2symlg` 无法生成 SymLG 的预测计错；LgEval 对缺失输出文件同样计错。gold 转换失败会单独报告并从官方分母排除。
- **覆盖率**：test2014 gold 986/986；test2016 1,145/1,147；test2019 1,197/1,199。极少数官方 caption 本身无法被 `tex2symlg` 解析，具体 ID 见 [官方 SymLG 结果](structural_exp_rate.md)。
- **不可混表**：官方 ExpRate 比 Norm-EM 更接近“结构正确”的定义，二者可以并列，但不能互相替代；也不能把本表的 gold-LaTeX 口径直接写成“CROHME 排行榜复现”。

逐 split 结果、转换失败清单和复现命令见 [官方 SymLG 结构 ExpRate](structural_exp_rate.md)。

### 6.5 统计

主比较使用相同 `sample_id` 的配对 bootstrap（2,000 次，seed 42）；E1 按样本抽样，E2 因只有 7 位 writer，采用 writer-cluster bootstrap，区间更保守。单 seed 的 CI 只反映样本抽样不确定性，不覆盖训练随机性；不宣称统计上的 SOTA。

## 7. 主结果

### 7.1 E1：CROHME 官方 test

| 模型 | test2014 | test2016 | test2019 | 合并 Norm-EM |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 33.27% | 28.95% | 24.35% | **28.57%** |
| M2 Qwen 零样本 | 56.39% | 50.13% | 51.04% | **52.31%** |
| M3 Qwen LoRA | 66.53% | 59.81% | 60.80% | **62.15%** |

配对 bootstrap：

| 对比 | 差值 | 95% CI |
| --- | ---: | --- |
| M2 − M1 | +23.74 pp | [21.94, 25.60] |
| M3 − M1 | +33.58 pp | [31.75, 35.47] |
| M3 − M2 | +9.84 pp | [8.40, 11.44] |

三个 split 的排序一致：**M3 > M2 > M1**。

官方 SymLG 结构 ExpRate（gold-LaTeX 口径；官方分母 test2014 N=986、test2016 N=1,145、test2019 N=1,197）：

| 模型 | test2014 | test2016 | test2019 | 合并 |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 33.27% | 29.61% | 25.15% | **29.09%** |
| M2 Qwen 零样本 | 64.60% | 58.25% | 59.31% | **60.52%** |
| M3 Qwen LoRA | 66.73% | 61.92% | 63.16% | **63.79%** |

仅结构率（LgEval `Structure`，忽略符号类别）：

| 模型 | test2014 | test2016 | test2019 | 合并 |
| --- | ---: | ---: | ---: | ---: |
| M1 BTTR | 51.42% | 47.07% | 43.19% | **46.97%** |
| M2 Qwen 零样本 | 82.96% | 80.96% | 82.79% | **82.21%** |
| M3 Qwen LoRA | 83.87% | 85.15% | 82.54% | **83.83%** |

官方 SymLG 是独立的第二口径：它比较符号图结构，不是层 A 的词法匹配。三个模型的
官方率都高于 Norm-EM（M1 +0.52 pp、M2 +8.21 pp、M3 +1.64 pp，合并值），
但逐样本检查显示 **所有 Norm-EM 正确的样本也都 SymLG 正确**（9 个 model/split
的“仅 Norm-EM”均为 0）；差值全部来自“写法不同但符号图相同”的格式项，例如
`q_t`/`q_{t}`、`$...$`、`\left...\right`、`\ `。因此官方率更适合衡量结构，
Norm-EM 更适合衡量严格词法复现；二者并列，不能互相替代。完整方法、覆盖率、
转换失败和逐样本差异见 [官方 SymLG 结构 ExpRate](structural_exp_rate.md)。
test2016/test2019 各有 2 条 gold caption 无法被 `tex2symlg` 解析，官方分母为
1,145/1,197；不能把本表写成 CROHME 排行榜复现。

### 7.2 效率、格式与失败（E1）

| 模型 | Raw EM | SER | NED | Render | Failure | p50 | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 | 28.57% | 27.05% | 26.61% | 92.95% | 7.05% | 212–308 ms | 418–612 ms |
| M2 | 5.04% | 11.97% | 11.22% | 99.61% | 0.36% | 525–678 ms | 1,566–2,023 ms |
| M3 | 0.12% | 8.71% | 8.03% | 99.88% | 0.09% | 883–1,184 ms | 2,334–3,091 ms |

BTTR 最快、显存最小，但精度最低；M3 精度最高、时延最高；M2 居中。M1 的 Raw EM 与 Norm-EM 相同，是因为 BTTR 输出保留 token 空格、与 CROHME gold 风格接近；M2/M3 的 Raw EM 低主要是紧凑 LaTeX 与空格分隔 gold 的格式差异，不能说明识别差。

M1 的 failure 主要来自不可渲染/不平衡括号/截断；M2/M3 的 render 与 failure 都接近饱和。

### 7.3 E2：490 条真实照片

| 模型 | Norm-EM | Raw EM | SER | NED | Render | Failure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | **16.73%** | 0.00% | 48.93% | 42.81% | 85.10% | 15.10% |
| M2 Qwen 零样本 | **62.45%** | 8.78% | 6.44% | 7.03% | 99.80% | 0.20% |
| M3 Qwen LoRA | **83.67%** | 83.67% | 2.15% | 2.39% | 100.00% | 0.00% |
| AUX BTTR seed7 | 6.33% | 0.00% | 126.96% | 62.46% | 68.57% | 33.06% |

E2 配对 bootstrap（writer cluster）：

| 对比 | 差值 | 95% CI |
| --- | ---: | --- |
| M2 − M1 | +45.71 pp | [36.73, 53.27] |
| M3 − M1 | +66.94 pp | [58.16, 75.11] |
| M3 − M2 | +21.22 pp | [15.51, 27.35] |

关键分组（完整表见 [E2 报告](e2_photo_test_results.md)）：

- M3 在 7 位成员上为 **75.71%–95.71%**；M2 为 **45.71%–74.29%**；M1 为 **4.29%–28.57%**。
- M2/M3 最弱的是“上下标与求和/积分”（M3 75.71%、M2 42.86%）；M1 最弱的是“复杂嵌套”10.00%，其次才是上下标/求和 12.86%。
- M3 的 80 条错误中 42 条只差 1 个 token；主要混淆是 x↔X、p↔P、j↔i、α→a、9↔q。
- M2 的严格失败中有 61 条仅由 `\left/\right`、`\limits`、`\,` 等格式造成；格式诊断约 74.90%。
- BTTR 74 条 invalid 中 72 条是 `UNBALANCED_BRACES`，说明真实照片上不仅“识别错”，还会输出结构损坏。

**E2 的有效性边界：**

- 490 条公式来自训练公式分布；459/490 标签在 adapter train 中。M3 在已见 459 条为 83.88%，在 31 条未见标签为 80.65%；M2 分别为 61.66% 和 74.19%；M3−M2 从 +22.22 pp 缩小到 +6.45 pp。31 条样本太小，不能单独作为强泛化结论。
- E2 是“受控纸面照片”测试，不是任意真实场景；照片为单行、BTTR 词表内公式，不含矩阵/多行。
- photo_test 不能替代 E1 官方 test；E2 的绝对分数也不应被宣称为通用照片识别水平。

### 7.4 seed7 附录

seed7 是同伴独立重训的 BTTR（官方上游代码、seed 7、60 epoch、val441 ExpRate 56.69%）。E1-AUX 使用离线 canonical 配置得到 33.27/31.82/29.61，合并 **31.45%**；E2-AUX 使用同伴 `partner` 预处理得到 **6.33%**、33.06% failure。其失败与图片宽度强相关：宽度 >1200 时 failure 53.23%，因为同伴预处理只在宽高比 ≥3 时缩到高 100，本数据大量 2–3 宽高比大图未缩放。seed7 只作附录，不进入主表。

### 7.5 E2-B：210 条训练公式不相交实拍

2026-12-14 导入 210 张 test-only 照片到独立 data root；三个主模型串行完成
210/210 推理与评分，`check_e2b_photo_test.py` PASS。原 490 条 `photo_test`
manifest/fingerprint/图片未改动。完整数据审计、分组和错误分析见
[E2-B 报告](e2b_photo_test_210_results.md)。

| 项目 | 状态 |
| --- | --- |
| 公式清单 | 210 条，7 人 ×30，7 类 ×30 |
| 与 adapter/本仓库训练池标签重叠 | **0** |
| 与当前 490 条标签重叠 | 0 |
| 照片导入 | 210/210；审计 PASS |
| 模型评测 | M1/M2/M3 各 210/210；PASS |

| 模型 | Norm-EM | Raw EM | SER | NED | Render | Failure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | **17.62%** | 0.00% | 47.13% | 42.95% | 84.76% | 15.24% |
| M2 Qwen 零样本 | **60.00%** | 9.52% | 8.37% | 8.47% | 100.00% | 0.00% |
| M3 Qwen LoRA | **73.33%** | 73.33% | 5.24% | 5.94% | 100.00% | 0.00% |

E2-B 配对 bootstrap（writer cluster）：

| 对比 | 差值 | 95% CI |
| --- | ---: | --- |
| M2 − M1 | +42.38 pp | [34.29, 51.43] |
| M3 − M1 | +55.71 pp | [48.10, 63.81] |
| M3 − M2 | +13.33 pp | [10.00, 16.19] |

与 E1/E2 的对照：

| 模型 | E1 合并 | E2 490 | E2-B 210 | E2-B − E2 |
| --- | ---: | ---: | ---: | ---: |
| M1 | 28.57% | 16.73% | 17.62% | +0.89 pp |
| M2 | 52.31% | 62.45% | 60.00% | −2.45 pp |
| M3 | 62.15% | 83.67% | 73.33% | **−10.34 pp** |

关键结论：

- E2 的 459/490 标签在 adapter train 中，E2-B 为 0/210；M3 从 83.67% 降到
  73.33%（−10.34 pp），说明 E2 的绝对值和“M3 大幅领先”的幅度有一部分来自
  公式熟悉度，不能把 83.67% 当作未见公式泛化。
- 但 M3 在 E2-B 仍比 M2 高 13.33 pp，CI 不含 0；LoRA 在训练公式不相交的照片上
  仍有可测增益，不能把 E2 的高分全部归因于“背答案”。
- 分组弱点仍是复杂嵌套（M3 60.00%）、根式（62.22%）、下标（67.53%）；
  每类仅 30–77 条，不能过度解读。
- E2-B 仍只有 210 条干净单行照片，且 1 条疑似 gold/照片不一致（`_0112`，保留
  不修改）；不能外推到任意真实场景、矩阵/多行或官方榜单。

## 8. 消融、鲁棒性与未完成实验

### 8.1 E5：200 条 test2019 的合成退化

E5 检查同一批官方 test 公式在模糊、旋转和亮度/阴影退化下，三个模型的精度下降是否不同。它使用 **200 条 test2019 源公式 × 7 个条件**：clean、轻/重高斯模糊、轻/重旋转、轻/重亮度-方向阴影。200 条按主结构比例抽样（integral/sum 23、root 32、fraction 39、superscript 35、subscript 18、plain 53），主结构内部再按 gold token 长度分箱抽样；选择只看 gold 结构与长度，不看模型输出。选中集合有 32 条 `nested`，且与同伴 adapter 训练 manifest 的精确规范化标签重叠为 **0/200**（test2019 全量也只有 3/1,199），因此 M3 的 clean 结果不是“公式已见过”的解释。

7 个条件共享同一组 `sample_id`，因此每个模型有 1,400 条预测（200×7；三模型共 4,200 条），但它们是**重复测量**，不是 1,400 条独立样本；所有差值都用同一 `sample_id` 配对。退化参数先在内部 val 的 6 条公式上做可读性校准并冻结，之后才对 test 子集执行；没有用 test 结果回调参数。具体参数：

| 条件 | 变换 |
| --- | --- |
| clean | 原始 canonical PNG（白底黑字） |
| blur-light / heavy | 高斯模糊 σ=0.7 / 1.5，再按短边缩放 `clamp(min(H,W)/100, 0.75, 1.5)` |
| rotate-light / heavy | 旋转 U(−5°,+5°) / U(−12°,+12°)，白色填充，`expand=True` 不裁断 |
| illum-light / heavy | gamma 0.85 / 0.65，加随机方向阴影，深度 0.12 / 0.30 |

M1 使用与 E1 相同的 `configs/bttr.yaml`（legacy 灰度反转，`binarize: false`），以保持“只改图像”的单变量；M2/M3 的 prompt、图像预算和 decode 与 E1 相同。E5 只报告 `latex-v2-strict` Norm-EM；E1 的官方 SymLG 结果已补，但不把 E1 的 SymLG 结果外推到 E5。

E5 的完整结果（含配对 CI、结构分组和失败码）见 [E5 结果报告](e5_degradation_results.md)。主表：

| 条件 | M1 BTTR | M2 零样本 | M3 LoRA |
| --- | ---: | ---: | ---: |
| clean | 25.50% | 54.00% | 65.50% |
| blur-light | 21.50% (−4.00) | 57.00% (+3.00) | 65.00% (−0.50) |
| blur-heavy | **3.50% (−22.00)** | 56.50% (+2.50) | 66.00% (+0.50) |
| rotate-light | 26.00% (+0.50) | 55.00% (+1.00) | 66.50% (+1.00) |
| rotate-heavy | 25.00% (−0.50) | 54.00% (0.00) | 68.00% (+2.50) |
| illumination-light | 25.00% (−0.50) | 55.50% (+1.50) | 67.00% (+1.50) |
| illumination-heavy | **6.50% (−19.00)** | 53.00% (−1.00) | 64.00% (−1.50) |

括号内为相对 clean 的配对 Δ（pp）；M1 的两个重条件 95% CI 分别 [−28.0, −16.5] 和 [−25.0, −13.5]，不含 0；M2/M3 所有条件 CI 含 0。M3 仍是全部条件绝对值最高的模型。 E5 的 clean 值（25.5%/54.0%/65.5%）与 E1 全量 test2019（24.35%/51.04%/60.80%）不完全相同：子集按结构配额抽取，不是简单随机样本；因此应看配对 Δ，不能把 E5 绝对值替换 E1 主表。

![E5 三模型鲁棒性曲线](../../reports/phase5/e5_degradation.png)

![E5 重退化下的结构差异](../../reports/phase5/e5_structure_drop.png)

**E5 的结论：**

- **BTTR 的脆弱点是“笔画被抹平/背景变灰”，不是几何位置。** 重模糊 25.5%→3.5%，重亮度/阴影→6.5%；轻/重旋转和轻模糊/轻亮度都在 ±0.5 pp 内。51 条 clean-correct 中，重模糊丢掉 44 条（86.3%）、重阴影丢掉 39 条（76.5%）。
- **Qwen 零样本对 6 个退化都稳**：53.0%–57.0%，配对 Δ −1.0 到 +3.0 pp，所有 CI 含 0；重模糊下 15 条被救回、10 条变错，净 +2.5 pp。
- **LoRA 没丢掉这种鲁棒性**：64.0%–68.0%，Δ −1.5 到 +2.5 pp，CI 全含 0；M3 仍最高。
- **结构上**，M1 在重退化下 subscript/root/fraction 损伤最大（−30.6/−26.6/−24.4 pp）；M3 只有 subscript 明显（−8.3 pp）和 plain（−2.8 pp）；M2 的 fraction 为 −5.1 pp，其余结构为 −0.0 到 +4.3 pp。
- 这些是 test2019 的 200 条重复测量，不是 1,400 条独立样本（每个模型）；不能外推到真实照片或任意退化。M1 使用 E1 的 legacy 反色（`binarize: false`），重亮度下的下降同时包含预处理因素。

### 8.2 其他消融与未完成项

| 项目 | 观察 | 状态/限制 |
| --- | --- | --- |
| BTTR 照片二值化 | 16 张干净 val：原逻辑 9/16，背景归一化+Otsu 9/16；照片模拟 0/16→9/16；真实照片仍常错 | 完成诊断；E2 M1 使用 `binarize: always` + max_width 450 |
| E2 M1 `auto` vs `always` | 16 val + 16 照片模拟：均 9/16 clean、9/16 photo；`always` 使 490 张统一走 Otsu+限宽 | 完成；选择 `always` |
| 零样本 P4 vs P6 | P4 v2 55.43%；P6+65536 54.52%；prompt 与图像预算同时变化 | 非单变量消融，不能归因 |
| E1-AUX seed7 | 31.45%，test2016/2019 高于 M1；E2-AUX 6.33% | 附录，不替换 M1 |
| hard-case 增量 LoRA | 3,453 hard train；3,368 已在 adapter train，仅 85 未见；adapter 已 3 epoch/val441 76.9% | 仅计划，**未训练**；不建议盲目增量 |
| E4 25% 数据效率 | 探索性 25% smoke 已通过；正式 25% 训练未启动 | 未完成；无 100% 对照 |
| E5 合成退化 | 200 条 test2019 × 7 条件；见 §8.1 | 完成 |
| E2-B 210 条 | 210/210；M1 17.62%、M2 60.00%、M3 73.33% | 完成 |

**结论：** 目前可报告的是 E1/E2 主实验、E1/E2-AUX、E3 单人复核、E5 合成退化、官方 SymLG 结构 ExpRate（E1）和预处理/格式诊断；E4 正式实验仍未启动（仅 25% smoke 通过），E2-B 已完成，E3 第二 reviewer 未做。

## 9. 失败分析

### 9.1 E1 官方 test

E1 三个 split 共 3,332 条/模型，错误案例 5,230 条（三模型合计）。层 A 主表下：

| 结构 | M2 零样本 | M3 LoRA | M1 BTTR |
| --- | ---: | ---: | ---: |
| integral_sum | 30.08% | 46.61% | 15.72% |
| subscript | 35.21% | 48.23% | 17.50% |
| nested | 39.40% | 50.61% | 14.89% |
| superscript | 40.31% | 52.98% | 17.54% |
| fraction | 48.82% | 58.78% | 25.05% |
| root | 54.58% | 61.83% | 28.44% |
| plain | 69.59% | 73.76% | 37.05% |

重灾区：**求和/积分、下标、嵌套、长公式、上下标附着、大小写/希腊字母近形符号**。长公式 ≥30 token 的 M2/M3 分别为 30.59%/41.65%，明显低于短公式；截断不是主因（M2 只有 2/3,332、M3 只有 1 个 `finish_reason=length`）。

M2 的层 B 诊断可额外解释 195 个失败，M3 37 个，M1 16 个；这些多为 `\left/\right`、单 token 花括号等布局差异。`\ldots`/`\cdots` 不合并，不能把不同命令当作严格等价。

代表性错误：

```text
gold: q_{t}=2q          pred: q_t=2q                 （格式/花括号）
gold: \lim_{n\to\infty} pred: \lim_{n\rightarrow\infty} （严格别名，层 A 处理）
gold: \int...\ldots     pred: \int...\cdots           （不同省略号命令，不能合并）
gold: x_{k}xx_{k}+...   pred: x_{k}x_{2_{k}}+...     （上下标归属）
```

![E1 真实 bad case 拼图](../../reports/phase7/bad_cases_e1.png)

**图注：** E1 真实预测错误示例。上排左/中为 M1 BTTR 的不平衡括号/长公式退化；上排右与下排左为 M2 零样本的嵌套分式/上下标错误；下排中/右为 M3 LoRA 的下标归属与上下标混淆。每个卡片显示原测试图、Gold、预测、status、编辑距离和结构标签；样本 ID 分别为 `crohme_test2014_18_em_12`、`18_em_2`、`20_em_27`、`18_em_2`、`18_em_0`、`18_em_22`。这些都是从冻结 predictions 中直接取出的真实错误，不是手工构造。

官方 SymLG 交叉检查补充了一个重要事实：9 个 model/split 中“仅 Norm-EM 正确”的样本数都是 0，即所有词法精确匹配的样本也都结构正确；官方率高于 Norm-EM 的部分全部是 `q_t`/`q_{t}`、`$...$`、`\left...\right` 等格式等价写法，不是真实错误被改对。详见 [官方 SymLG 结构 ExpRate](structural_exp_rate.md)。

### 9.2 E2 真实照片

- **M1 BTTR**：16.73%，74 条 invalid，72 条 `UNBALANCED_BRACES`；大量输出退化为重复 `i/f/∞` 模式，说明二值化只解决输入极性/对比度，没有解决手写/拍摄域偏移。
- **M2 零样本**：62.45%，184 条错误；61 条严格失败仅由格式造成；主要错误是大小写/相似字形和上下标归属。
- **M3 LoRA**：83.67%，80 条错误，42 条只差 1 个 token；主要混淆 x↔X、p↔P、j↔i、α→a、9↔q、I→1。输出格式稳定（Raw EM = Norm-EM，render 100%）。
- **seed7**：6.33%，158/490 invalid；宽度 >1200 时 failure 53.23%，是预处理/尺度不匹配，不是纯模型能力结论。

![E2 真实照片 bad case 拼图](../../reports/phase7/bad_cases_e2.png)

**图注：** E2 490 张实拍中的三例真实错误：`photo_test_0001`（M1 把 `uv=-5/9` 读成 `u_p=5/q`）、`photo_test_0015`（M2 把 `p` 读成 `P`）、`photo_test_0017`（M3 把 `σ`/`j` 读成 `θ`/`i`）。卡片中的原测试图、Gold 和 Pred 均来自冻结 manifest/predictions；M2/M3 的错误更多是单 token 的符号/大小写混淆，而 M1 是结构性错误。

**E2-B 210 条训练公式不相交实拍**：M1 17.62%（32 条 invalid、31 条 `UNBALANCED_BRACES`）、M2 60.00%（84 条错误，26 条仅格式）、M3 73.33%（56 条错误，18 条只差 1 个 token）。M3 的主要残余错误仍是 x↔X、c↔C、γ→r、σ→b/α 等近形/大小写替换；M2 还包含 `\left/\right`、`\,` 等格式伪失败。`photo_test_210_0112` 的 gold 为 `\lim_{\gamma\to\infty}w=0`，照片与三个模型都更像 `r`，属于疑似数据不一致，保留不改为测试错误；完整表见 [E2-B 报告](e2b_photo_test_210_results.md)。

### 9.3 错误类型与启示

1. **格式/规范化**：零样本大量输出 `$...$`、`\left/\right`、`\,`，严格词法指标会低估；报告主表用层 A，层 B 仅诊断。
2. **结构/附着**：`^`/`_` 互换、下标内再下标、求和/积分上下限丢失，是 VLM 共同盲区。
3. **近形符号**：X/x、C/c、P/p、n/m、α/a、9/q，是剩余单 token 错误的主体。
4. **域/尺度**：BTTR 对纸面照片和输入尺度极敏感；seed7 的伙伴预处理未覆盖宽高比 2–3 的大图，失败率随宽度上升。
5. **测试集污染/难度**：E2 公式全部来自训练分布，M3 的 83.67% 有标签熟悉度偏差；E2-B 的训练公式不相交结果把 M3 降到 73.33%，但仍高于 M2 60.00%，因此既不能把 83.67% 当作未见公式泛化，也不能把 LoRA 增益全部归因于“背答案”。

### 9.4 E3 结构/长度分组与复核

E3 使用 E1/E2 的冻结预测，不重新推理。结构按 gold 多标签（fraction、root、superscript、subscript、integral_sum、nested、plain）分组；长度主表改用 **train 7,951 条的 tertile**：短 ≤8、中 9–19、长 ≥20，旧绝对分组保留在 CSV。完整表、图和复核包见 [E3 报告](e3_failure_review.md)。

| E1 结构 | N | M1 | M2 | M3 |
| --- | ---: | ---: | ---: | ---: |
| integral_sum | 369 | 15.72% | 30.08% | 46.61% |
| subscript | 960 | 17.50% | 35.21% | 48.23% |
| nested | 571 | 14.89% | 39.40% | 50.61% |
| plain | 888 | 37.05% | 69.59% | 73.76% |

| E1 长度 | N | M1 | M2 | M3 |
| --- | ---: | ---: | ---: | ---: |
| short（≤8） | 1,001 | 46.05% | 63.44% | 69.03% |
| medium（9–19） | 1,224 | 31.86% | 55.80% | 65.52% |
| long（≥20） | 1,107 | 9.12% | 38.39% | 52.21% |

E2 的结构结论同向：M3 在 7 个 writer 上为 **75.7%–95.7%**，M2 为 **45.7%–74.3%**，M1 为 **4.3%–28.6%**；integral_sum M3 71.43%、M2 42.86%、M1 11.69%。E1 中两个 VLM 都错、M1 对的样本只有 **96** 条，而两个 VLM 都错共 **1,055** 条；M1 的局部优势不足以改变总体排序。

E3 的自动错误分类覆盖全部 6,361 条错误（E1 5,230、E2 1,131），多标签统计 substitution/missing/extra/structure/invalid。固定 seed 20261213 抽取 **104 条**复核样本：E1 错误 30、E2 错误 40（含 seed7）、跨模型对照 20、E2 正确样本 QA 14。**104 不是 104 条错误**：跨模型样本有些模型正确，QA 样本三模型都正确。

**reviewer1 已完成单人复核 104/104。** 70 条单模型错误样本的人工标签（多标签）：

| 模型 | N | substitution | structure | extra | missing | invalid | other |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 BTTR | 20 | 17 | 14 | 11 | 10 | 4 | 0 |
| M2 零样本 | 20 | 13 | 4 | 5 | 8 | 0 | 1 |
| M3 LoRA | 20 | 18 | 4 | 3 | 3 | 0 | 0 |
| AUX seed7 | 10 | 10 | 8 | 8 | 1 | 6 | 0 |
| **合计** | **70** | **58** | **30** | **27** | **22** | **10** | **1** |

自动标签与人工标签完全集合一致 **55/70（78.6%）**。人工标记上下标附着 27 candidate/2 confirmed、分母范围 11 candidate/2 confirmed；70 条错误样本没有“擅自化简/纠正”confirmed。**5 条 M2 零样本样本的备注明确认为只是花括号/布局差异、不能算错**（`e3-0045/0050/0096/0099/0101`），说明严格 Norm-EM 对 M2 有格式低估；但 5/70 是抽样描述，不是全量伪失败率。

E2 的 14 条正确 QA 和 40 条错误样本图像均与 gold 一致，人工检查 **54/54 未见 data issue**；但这只是抽样。当前复核状态是 **`human_single_reviewer_completed`：reviewer1 104/104，`two_person_reviewed=false`，第二 reviewer 仍是 `pending`**；尚未做双人独立标注和 Cohen's kappa。因此 E3 自动分组 PASS，单人复核完成，但不能写成“双人人工复核完成”。

## 10. 系统实现：Web 工作台

### 10.1 架构

```text
Windows browser
  │  SSH -L 8110:127.0.0.1:8110
  ▼
FastAPI (cv-web, 127.0.0.1:8110)
  ├─ SQLite data/app/cogniverse.sqlite3
  │    notes.content_md / jobs / predictions / photo_samples
  ├─ local images data/app/images/<uuid>.png
  ├─ bounded serial job queue
  │    ├─ BTTR worker      127.0.0.1:8011
  │    ├─ BTTR seed7 worker 127.0.0.1:8014
  │    ├─ Qwen zero worker 127.0.0.1:8012
  │    └─ Qwen LoRA worker 127.0.0.1:8013
  └─ static React build app/frontend/dist
```

- 模型 worker 各自使用独立环境；Web 环境不安装 PyTorch。
- 四个 worker 常驻 GPU 0；同一 worker 单飞，API 串行调度；四个模型同时常驻约 19–21 GiB 显存。
- 服务只绑定 `127.0.0.1`，通过 SSH 端口转发使用；默认端口 8110（8000/8100 被其他用户占用，未终止他人进程）。
- 实验看板只读 `results/runs`、实验计划、训练日志和 `nvidia-smi`；应用 DB 与实验记录分离。

### 10.2 功能

![Web 工作台](../../reports/phase6/web-workbench.png)

![多区域裁剪](../../reports/phase6/web-multicrop.png)

- **识别**：上传 PNG/JPEG/WebP；50%–400% 缩放；拖动/框选切换；多矩形区域分别裁剪、识别；全图模式；单模型或多模型对比；部分失败不影响其他模型。
- **模型**：BTTR（本仓库 Phase 2）、BTTR seed7（同伴附录）、Qwen 零样本、Qwen LoRA；显示真实 revision 短哈希、时延、原始输出折叠；不伪造置信度。
- **笔记**：Markdown 编辑/分栏/预览；标题、列表、表格、引用、图片、代码块（Java/Python/C/C++/JavaScript/TypeScript/JSON/bash，默认自动高亮）；行内/块公式；自动保存、Ctrl+S、切换前保存；导出 `.md`/`.tex`。
- **插入**：公式块、上传图片识别公式、图片、可选行列的表格、代码块；识别结果按最后光标/选区插入。
- **实验看板**：真实 run 指标表/条形图、计划状态、实时评测/训练进度、GPU、Web 队列；指标中文说明；缺结果显示未完成。
- **实验详情（2026-12-12 新增）**：点击任意已完成 run 的“详情”，可切换同 split 的其他模型 run，查看逐例原测试图、Gold、模型原始输出/规范化预测、status、编辑距离和结构标签；支持“仅看错误”、按结构标签/writer 筛选、搜索 sample ID；Gold 与预测同时显示渲染公式和 Raw 原文（`latex_raw` / `raw_output`）；Raw 默认折叠，点击展开，便于观察空格、外层 `$`、花括号和别名差异。并可查看按编辑距离排序的典型 bad case 和按标签/writer 汇总的重灾区。
- **实拍标注**：120 条单条修补平台；主采集使用 490 条 Markdown/PDF 清单，按编号收图。
- **E3 复核（2026-12-13 新增）**：顶部 **E3 复核** 或 `?view=e3`；展示 E1/E2 结构、train-tertile 长度、E2 writer 表和 E3 图；固定 seed 104 条样本按子集/状态/搜索筛选，逐例显示原图、Gold、M1/M2/M3 的渲染与折叠 Raw（Gold 用 `latex_raw`，模型用 `raw_output`）；可勾选错误类型、特殊标记、E2 数据问题并保存草稿/已复核；支持导出当前 reviewer 的 CSV。复核状态写入独立 `e3_reviews` 表，不覆盖原始 CSV；页面显示单人复核完成（reviewer1 104/104），第二 reviewer 可用另一个 reviewer 名称复用同一表单。

![Markdown 渲染](../../reports/phase6/web-markdown.png)

![插入内容与代码高亮](../../reports/phase6/web-content.png)

### 10.3 安全与数据

- 图片解码后重新编码 PNG、随机 UUID 文件名、路径由 DB storage key 决定；SQL 参数化、外键、WAL。
- Markdown 经 marked + DOMPurify；KaTeX `trust=false`；代码高亮 highlight.js；外部图片标签被移除，避免第三方请求。
- 错误响应不返回内部路径/traceback；CORS 限本地；默认无认证、单用户，**不得公网暴露**。
- 用户编辑与模型预测分离；实验预测独立 JSONL，不读应用 DB 作为主实验来源。

### 10.4 真实联调

| 项目 | 结果 |
| --- | --- |
| 四模型 UI/真实推理 | 四个标签均出现，worker ready；单次请求全部返回 |
| 多区域 | 3/3 区域完成；BTTR/seed7/零样本/LoRA 均返回 |
| 时延（Web 单样本） | BTTR 368.8 ms、seed7 408.2 ms、零样本 1641.8 ms、LoRA 1774.0 ms |
| 笔记/导出 | 创建、改名、搜索、编辑、删除、md/tex 导出通过 |
| Markdown | 表格、代码、引用、图片、行内/块公式渲染；`<script>` 不执行 |
| 裁剪/缩放 | 50%–400%；150% + 拖动后归一化框选误差 <1e-6 |
| 部分失败 | 停 VLM worker：BTTR ok，Qwen `MODEL_UNAVAILABLE`，job `partial_failed` |
| 测试 | 全量 Python 64 passed / 2 skipped；Web API 13 passed；前端 3 passed |

### 10.5 应用限制

- 90° 旋转未实现；运行中 GPU 任务不可取消；后台任务超时后仍需等待锁。
- 单用户、本地、无认证；不支持并发/多用户/公网。
- Markdown 预览不加载外部图片；`.tex` 是 Markdown 子集 best-effort，中文需 XeLaTeX/LuaLaTeX + CJK。
- 识别范围是单公式，不是整页自动 OCR；不支持矩阵/多行的主流程。
- 模型 worker 需要 GPU 常驻；共享服务器上不能终止他人进程。

## 11. 讨论、局限与展望

### 11.1 可以支持的结论

1. 在冻结的统一评测下，**同一 Qwen3-VL-4B 基座的 LoRA 优于零样本，零样本优于本项目 BTTR**（E1 官方 test：62.15% > 52.31% > 28.57%）。
2. **BTTR 的效率优势明确**：6.4M 参数、单卡 2h22min 训练、推理 p50 约 0.21–0.31 s；但官方 test 精度最低，真实照片域偏移更严重。
3. **LoRA 的增益在上下标/嵌套结构上更明显**；零样本的主要问题是输出格式和大小写/近形符号，LoRA 显著改善格式稳定性。
4. **真实照片与 CROHME 图像存在明显域差异**：E2 上 VLM 分数上升、BTTR 下降；BTTR 二值化是必要预处理但不足以解决照片问题。
5. **工程交付可用**：四真实模型 Web、Markdown 笔记、多区域裁剪、实验看板、实拍标注和导出均已在真实服务上验证。
6. **合成退化下，BTTR 对重模糊（clean 25.5% → 3.5%）和重亮度/阴影（→6.5%）最脆弱；旋转与轻退化净变化接近 0**；Qwen 零样本在全部 6 个退化条件下均未显著下降（53.0%–57.0%，clean 54.0%；所有配对 CI 含 0）；LoRA 在全部退化下也稳定（64.0–68.0% vs clean 65.5%，所有配对 CI 含 0），完整结果见 §8.1。E5 的配对下降、结构差异和失败码见 §8.1，不能把该结论外推到真实照片或任意退化。
7. **E3 的人工复核确认了“格式伪失败”与“真实结构错误”并存**：70 条错误样本中 substitution 58、structure 30；自动/人工完全一致 55/70；5 条 M2 样本被人工判为仅花括号/布局差异，支持层 B 的诊断方向。E3 仍是 reviewer1 单人 104/104，第二 reviewer 未做，不能写成双人复核完成。
8. **E2-B 把“公式熟悉度”从 E2 的高分中分离出来**：在 210 条训练公式不相交实拍上，M1/M2/M3 为 17.62%/60.00%/73.33%；M3 比 E2 490 的 83.67% 低 10.34 pp，但仍比 M2 高 13.33 pp（writer-cluster CI [10.00,16.19]）。因此 E2 的 83.67% 有乐观偏差，但 LoRA 的增益不全是“背答案”。

### 11.2 不能声称的内容

- **不能**把 Norm-EM 当作 CROHME 官方结构 ExpRate；官方 SymLG 已单独报告（gold-LaTeX 口径），二者不能混表或互相替代。
- **不能**把 E2 的 83.67% 当作未见公式/任意真实场景的泛化；490 条公式与 adapter train 高度重叠，E2-B 已完成：M3 73.33%，比 E2 的 83.67% 低 10.34 pp，但仍比 M2 高 13.33 pp（见 §7.5）。
- **不能**把 M3 说成本仓库自己训练的 Phase 4 结果；adapter 是同伴外部产物，训练划分不同，val884 被污染。
- **不能**把 BTTR 的 30 epoch 课程复现说成论文 300 epoch 四卡训练的精确复现。
- **不能**声称 SOTA、通用手写 OCR、任意矩阵/多行/整页识别。
- **不能**声称零样本完全无预训练污染；Qwen3-VL 预训练语料无法完全审计。
- **不能**把 E5 的 200 条合成退化当作真实照片或任意拍摄条件；E5 只覆盖 test2019 的模糊/旋转/亮度-阴影，且是重复测量，不是 1,400 条独立样本（每个模型）。

### 11.3 局限

| 类别 | 局限 |
| --- | --- |
| 数据 | 训练/测试为 CROHME/BTTR 离线图；真实照片为 490 条受控单行公式（E2，公式与训练重叠）加 210 条训练公式不相交补充（E2-B）；无矩阵/多行；E2-B 仅 210 条且含 1 条疑似数据不一致 |
| 模型 | M3 外部 adapter；单 seed；BTTR 30 epoch；零样本/LoRA 仅 4B；未做多模型规模/视觉模块消融 |
| 指标 | 官方 SymLG 已补 E1（gold-LaTeX 口径，非 InkML 真值图）；E2/E5 只报 Norm-EM；Raw EM 跨 split 不可比；层 B 只是诊断 |
| 实验 | E4 正式实验未启动（25% smoke 通过）、E3 双人复核待补；E2-B、E5 已完成 |
| 工程 | 单用户本地 Web；无认证；无 90° 旋转；运行中任务不可取消；共享 GPU 时延波动 |
| 调研 | 产品功能按官方文档核查，未在统一协议下实测准确率/离线行为 |

### 11.4 展望

1. **E2-B 扩展**：当前 210 条训练公式不相交照片已完成；后续可扩到更大规模、更多 writer/公式，或补官方 SymLG 口径。
2. **官方结构 ExpRate**：E1 已完成官方 SymLG 全量转换与 LgEval 评测，单独报告、不与 Norm-EM 混表；后续若需要，可把同一套脚本扩展到 E2/E5，但必须重新核验 corpus 的 gold 来源和覆盖率。
3. **E5 扩展**：当前只做 test2019 200 条的模糊/旋转/亮度-阴影；后续可加透视、压缩噪声和真实照片退化，但仍不用于 photo_test 调参。
4. **hard-case 增量 LoRA**：只在 val/hard_dev 上选择，使用 train 中长/嵌套/上下标密集样本；adapter 已覆盖 92.5% hard-case，需谨慎评估。
5. **格式/近形符号优化**：约束解码、结构校验、大小写/希腊字母后处理；必须先在 val 上选方案，再到新的冻结集验证。
6. **应用扩展**：90° 旋转、批量导入、更多模型、离线部署、移动端；不得牺牲本地隐私边界。
7. **PPT/Word/讲稿**：按 Phase 7 要求制作 10 分钟 PPT、逐页讲稿、QA 和最终验收；本报告只是 Markdown 源稿。

## 12. 结论

CogniVerse 完成了从数据冻结、BTTR 重训、Qwen3-VL 零样本、同伴 LoRA 接入、统一评测、真实照片测试到本地 Web 工作台的闭环。最重要的真实结果是：

- **CROHME 官方 test（3,332 条）**：BTTR 28.57%、零样本 52.31%、LoRA 62.15%；
- **490 条受控实拍**：BTTR 16.73%、零样本 62.45%、LoRA 83.67%；seed7 附录 6.33%；
- **210 条训练公式不相交实拍（E2-B）**：BTTR 17.62%、零样本 60.00%、LoRA 73.33%；M3 比 E2 低 10.34 pp，但仍比 M2 高 13.33 pp（writer-cluster CI [10.00,16.19]）；
- **E5 合成退化（200 条 test2019 × 7 条件）**：BTTR clean 25.5%，重模糊跌到 3.5%、重亮度/阴影跌到 6.5%；旋转和轻退化净变化接近 0；Qwen 零样本在全条件稳定（53–57%），LoRA 在全条件稳定（64–68% vs clean 65.5%）；详见 §8.1；
- **官方 SymLG 结构 ExpRate（E1，gold-LaTeX 口径）**：M1/M2/M3 合并 **29.09% / 60.52% / 63.79%**；仅结构率 **46.97% / 82.21% / 83.83%**。所有 Norm-EM 正确样本也都 SymLG 正确；官方率更高来自格式等价写法，不是符号识别提升；
- **E3 结构/长度复核**：E1 长公式 M1/M2/M3 为 9.12%/38.39%/52.21%；reviewer1 完成 104/104 单人复核，70 条错误样本自动/人工完全一致 55/70，5 条 M2 样本被判为仅花括号/布局差异；第二 reviewer 待补；
- **工程**：四模型 Web、Markdown 笔记、多区域裁剪、实验看板和导出均可用；
- **边界**：M3 是外部 adapter，E2 公式与训练重叠；E1 官方 SymLG 已补（gold-LaTeX 口径），E2-B 已完成（210 条训练公式不相交实拍，M3 73.33%），E4 正式实验尚未完成（E4 smoke 已过），E5 只覆盖 test2019 200 条合成退化。

因此，本项目可以支持“在本课程冻结协议下，通用 VLM + LoRA 在手写公式转写和受控真实照片上优于专用 BTTR；BTTR 在 CROHME 域内更轻量但精度更低”的结论，但不能支持“已达到 SOTA”“可处理任意真实场景/矩阵/整页”的结论。后续应优先完成 E3 双人复核和 Phase 7 的 PPT/Word/讲稿交付；E2-B 与官方结构指标（E1）已补。

## 参考文献

1. Zhao, W., et al. *BTTR: A Bidirectional Transformer Model for Handwritten Mathematical Expression Recognition*. ICDAR 2021. <https://arxiv.org/abs/2105.02412>
2. Green-Wood/BTTR 官方代码，commit `43cabd43a3447ed62900182826325bd8810b9238`. <https://github.com/Green-Wood/BTTR>
3. CROHME 2014 论文. <https://www.cs.rit.edu/~rlaz/files/Crohme2014FinalVersion.pdf>
4. CROHME 2016 论文. <https://www.cs.rit.edu/~rlaz/files/icfhr_crohme2016.pdf>
5. CROHME 2019 论文. <https://www.cs.rit.edu/~rlaz/files/CROHME%2BTFD%E2%80%932019.pdf>
6. CROHME 官方资料. <https://mouchere-h.univ-nantes.io/home-page/projects/CROHME/>
7. Qwen3-VL 技术报告. <https://arxiv.org/abs/2511.21631>
8. Qwen3-VL-4B-Instruct 模型卡. <https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct>
9. Li, et al. *Uni-MuMER*. NeurIPS 2025. <https://proceedings.neurips.cc/paper_files/paper/2025/hash/bb992de895e886c2be79985835cb0ea4-Abstract-Conference.html>
10. Mathpix Snip 文档. <https://website.mathpix.com/docs/snip/overview>；图像转换. <https://website.mathpix.com/image-conversion>
11. MyScript Notes 数学对象说明. <https://help.myscript.com/notes/create-content/math/>
12. Microsoft OneNote Ink to Math. <https://support.microsoft.com/en-us/onenote/convert-your-ink-to-shapes-and-math-equations>
13. HTN 上游项目. <https://github.com/Lawliet7129/HTN>
14. KaTeX options. <https://katex.org/docs/options.html>
15. LLaMA-Factory 官方仓库. <https://github.com/hiyouga/LlamaFactory>

## 附录 A：复现与产物索引

### A.1 环境

| 环境 | 关键版本 |
| --- | --- |
| cv-bttr | CPython 3.12.14，torch 2.8.0+cu128，torchvision 0.23.0，Lightning 2.5.5 |
| cv-vlm | torch 2.8.0+cu128，Transformers 4.57.6，PEFT 0.18.1，Accelerate 1.11.0，LLaMA-Factory 锁定提交 |
| cv-web | FastAPI/SQLite/uvicorn；React 19 + TypeScript + Vite + KaTeX 0.19.1 |
| Node | v22.22.1（项目 nvm） |

数据/模型：

- dataset fingerprint `d0def5f1d2a0deb8fd87acc35fc94ab7076ac1d914cf49a33fae278b229e04ae`；
- BTTR checkpoint `best-025-006786.ckpt`，SHA `ef8987de...f70d`；
- Qwen revision `ebb281ec70b05090aa6165b016eac8ec08e71b17`；
- LoRA adapter SHA `cff9e863...41e4`；
- photo_test manifest SHA `84861f986a879c91dc6ada2b0960f948acdd852c4d1aa3f2deb89df816f5f1d8`。

### A.2 数据与评测

```bash
cd <PROJECT_ROOT>
UV=${UV_BIN:-/home/cxh/.local/bin/uv}
"$UV" sync --project envs/cv-eval --cache-dir .cache/uv --locked
PYTHONPATH=src envs/cv-eval/.venv/bin/python -m cogniverse.data.prepare
PYTHONPATH=src envs/cv-eval/.venv/bin/python -m cogniverse.data.audit
```

### A.3 BTTR 训练与评测

```bash
# 正式训练（GPU 0；30 epoch / 4h 自限；实际 8,522 s）
scripts/train_bttr.sh

# 续跑
scripts/train_bttr.sh --resume
```

```bash
# 统一 runner 示例（内部 val 单样本）
CKPT=checkpoints/bttr/phase2-main-seed42/checkpoints/best-025-006786.ckpt
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src:third_party/BTTR \
  envs/cv-bttr/.venv/bin/python -m cogniverse.evaluation.runner run \
  --model bttr --artifact "$CKPT" --config configs/bttr.yaml --device cuda:0 \
  --split val --sample-id <SAMPLE_ID> --output results/runs/<RUN> --purpose smoke
```

### A.4 VLM / E1 / E2

```bash
# E1 官方 test（需要显式确认；9 个 run）
CONFIRM=E1 scripts/run_phase5_e1.sh

# E2 490 条实拍（主表 + seed7 附录）
CONFIRM=E2 GPU_ID=0 \
  MODELS="bttr qwen3vl_zero qwen3vl_lora bttr_seed7" \
  scripts/run_phase5_e2.sh

# E2 分析
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e2_photo_test.py

# E2-B 210 条 test-only 实拍：导入 -> 串行推理/评分 -> 分析/完整性
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/import_photo_test_210.py
CONFIRM=E2B GPU_ID=0 scripts/run_phase5_e2b.sh
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e2b_photo_test.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/check_e2b_photo_test.py

# E5 合成退化：val 校准 -> 200 条 × 7 条件 -> 三模型
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/calibrate_e5_degradation.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/build_e5_degradation.py --n 200 --seed 42
CONFIRM=E5 scripts/run_phase5_e5.sh
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e5_degradation.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/plot_e5_degradation.py

# E3 结构/长度分组 + 固定 seed 复核样本（不重新推理）
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e3.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/plot_e3.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/check_e3.py
```

### A.5 210 条 test-only 与 E2-B

```bash
# 重新生成公式清单（仅在需要时）
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/generate_photo_test_210_testonly.py

# 导入已采集的 210 张照片到独立 data root
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/import_photo_test_210.py

# 三模型串行评测；仅 GPU 0；已有 scored 会跳过
CONFIRM=E2B GPU_ID=0 scripts/run_phase5_e2b.sh
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/analyze_e2b_photo_test.py
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/check_e2b_photo_test.py
```

### A.6 Web 工作台

```bash
scripts/build_web.sh
scripts/start_demo.sh      # 127.0.0.1:8110；GPU 0
# Windows: ssh -N -L 8110:127.0.0.1:8110 <user>@<server>
scripts/stop_demo.sh
```

### A.7 测试

```bash
CV_NODE="$PWD/.cache/nvm/versions/node/v22.22.1/bin/node" \
  PYTHONPATH=src envs/cv-eval/.venv/bin/python -m pytest -q
PYTHONPATH=app/backend:src envs/cv-web/.venv/bin/python -m pytest -q tests/web/test_web_api.py
npm --prefix app/frontend test
```

### A.8 主要产物

```text
results/runs/phase5-e1-*/                 E1 逐样本预测/评分
results/runs/phase5-e2-*/                 E2 主实验与 seed7 附录
results/runs/phase5-e5-*/                 E5 三模型 × 七条件
results/summary/main_results.json         E1 汇总
results/summary/bootstrap.json            E1 配对 bootstrap
results/summary/structural_exp_rate.json  E1 官方 SymLG 结构 ExpRate
results/summary/structural_exp_rate.csv   官方 SymLG 逐 split 表
scripts/evaluate_structural_exp_rate.py   官方 SymLG 复现脚本
docs/report/structural_exp_rate.md        官方 SymLG 完整分析
results/summary/e2_photo_test_results.json E2 汇总
results/summary/e2b_photo_test_210_results.json E2-B 汇总
reports/phase5/photo_test_210_import.json E2-B 导入审计
reports/phase5/photo_test_210_visual_qa.json E2-B 视觉 QA
reports/phase5/e2b_error_cases.csv     E2-B 错误案例
reports/phase5/e2b_completeness.json   E2-B 完整性检查
docs/report/e2b_photo_test_210_results.md E2-B 完整分析
results/summary/e5_degradation_results.json E5 配对汇总
results/summary/e3_group_metrics.json     E3 分组指标
results/summary/e3_review_results.json    E3 人工复核汇总
reports/phase5/e3_manual_review_web.csv   E3 reviewer1 复核导出
reports/phase5/e3_e1_structure.png        E3 E1 结构
reports/phase5/e3_e1_length.png           E3 E1 长度
reports/phase5/e3_error_types.png         E3 自动错误类型
reports/phase5/e3_cross_model.png         E3 跨模型
reports/phase5/e3_manual_review.csv       E3 固定 seed 复核表
reports/phase5/e3_review_packet.html      E3 复核包
docs/report/e3_failure_review.md          E3 完整分析
reports/phase5/e5_degradation.png         E5 鲁棒性曲线
reports/phase5/e5_structure_drop.png      E5 结构脆弱性
reports/phase5/e5_examples.png            E5 定性示例
docs/report/e5_degradation_results.md     E5 完整分析
reports/phase2/bttr_formal_curve.png      BTTR 训练曲线
reports/phase2/bttr_formal_examples.png   BTTR 示例
reports/phase3/vlm_zero_examples.png      零样本示例
reports/phase4/binarize_probe/            BTTR 二值化诊断
reports/phase6/web-*.png                  Web 截图
reports/phase7/bad_cases_e1.png           E1 真实 bad case 拼图
reports/phase7/bad_cases_e2.png           E2 真实照片 bad case 拼图
reports/phase5/e2_error_cases.csv         E2 错误案例
docs/report/e2_photo_test_results.md      E2 完整分析
docs/photo_test_testonly_210.md           210 条清单
```

## 附录 B：课程交付物与验收状态

| 要求 | 实现 | 证据 | 状态 |
| --- | --- | --- | --- |
| 技术报告（Markdown） | 本文件 | `docs/report/report.md` | PASS（初稿；Word 待生成） |
| 现有产品调研 | Mathpix/MyScript/OneNote/HTN | 第 2 节；`docs/report/background_research.md` | PASS（文档核查，未实测精度） |
| 传统 DL 路线 | BTTR 重训 | `results/runs/phase5-e1-bttr-*` | PASS |
| VLM 零样本 | Qwen3-VL P6 | `results/runs/phase5-e1-qwen3vl_zero-*` | PASS |
| LoRA 微调 | 同伴 adapter 接入/评测 | `results/runs/phase5-e1-qwen3vl_lora-*` | PASS（外部 adapter，非本仓库训练） |
| 官方 test | test2014/2016/2019 | `results/summary/main_results.json` | PASS |
| 真实照片 | 490 条 photo_test | `results/summary/e2_photo_test_results.json` | PASS（受控集；非公式不相交） |
| 训练公式不相交照片 | 210 条 test-only 实拍（E2-B） | `results/summary/e2b_photo_test_210_results.json` | PASS（M1 17.62%/M2 60.00%/M3 73.33%） |
| 结构/长度分组 | E1/E2 分组 + 固定 seed 抽样 | `docs/report/e3_failure_review.md`、`results/summary/e3_group_metrics.csv` | PASS（自动分组+单人复核 104/104；双人待补） |
| 官方结构 ExpRate | 官方 SymLG 全量转换 + LgEval（E1 冻结预测） | `results/summary/structural_exp_rate.json`、`docs/report/structural_exp_rate.md` | PASS（E1；gold-LaTeX 口径） |
| E4 25% 数据效率 | 探索性 25% smoke 通过；无 100% 对照 | `checkpoints/qwen3vl_lora/e4-25-smoke` | 未完成（正式训练未启动） |
| E5 合成退化 | test2019 200 条 × 7 条件；三模型完成 | `results/runs/phase5-e5-*`、`docs/report/e5_degradation_results.md` | PASS |
| Web/APP | 四模型工作台 | `docs/report/web_app.md`、截图 | PASS（单用户/本地） |
| 单测/构建 | 64 passed/2 skipped；Web API 13 passed；前端 3 passed + build | 本报告 A.7 | PASS |
| PPT + 10 分钟汇报 + 讲稿 | 未生成 | — | `NOT_RUN` |
| Word/PDF 版报告 | 未生成 | — | `NOT_RUN` |

**最优先待办：**

1. 补 E3 第二 reviewer 与 20 条跨模型/14 条 QA/10% 抽检仲裁（当前 reviewer1 104/104 单人已完成）；
2. E1 官方结构 ExpRate 已完成（gold-LaTeX 口径）；E4 仅保留探索性 25% smoke，正式训练待确认；E3 单人 104/104、E2-B 与 E5 已完成；
3. 生成 Word/PDF 报告、10 分钟 PPT、逐页讲稿、QA 和最终验收清单；
4. 在最终报告中继续披露 M3 provenance、E2 标签重叠、E2-B 210 条与 1 条疑似数据不一致、预训练污染，以及官方指标仅覆盖 E1、且为 gold-LaTeX 口径这一边界。
