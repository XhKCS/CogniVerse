# Phase 7｜技术报告、PPT/讲稿与最终验收

日期 2026-12-12 至 2026-12-19。范围：按课程 PDF 三项交付、Phase 7 提示词、《技术报告V1优化指导提示词》《技术报告V2优化指导提示词》与《技术报告V3优化指导提示词》完成技术报告多轮优化与交付前终校；PDF 由 LaTeX（XeLaTeX + latexmk）直接排版生成，Word 版暂时不生成；PPT 与逐页讲稿已完成，QA 和最终验收尚未生成。

## 状态总览

| 项目 | 状态 | 产物/证据 |
| --- | --- | --- |
| 交付物要求核查 | PASS | 课程 PDF 第 1–6 页；Phase 7 prompt；SRS |
| 技术报告 Markdown | PASS（自包含、已优化） | [docs/report/report.md](../report/report.md) |
| 摘要/关键词/背景/意义 | PASS | report.md 摘要、§1 |
| 现有产品调研 | PASS（文档核查） | report.md §2；Mathpix/MyScript/OneNote/HTN，均附来源引用 |
| 相关工作 | PASS | report.md §2；BTTR/CROHME/Qwen3-VL/Uni-MuMER |
| 数据与实拍 | PASS（含边界） | report.md §3；CROHME、490 实拍、210 test-only |
| BTTR 方法/复现 | PASS（理论深化+论文对照） | report.md §3.2、§5.1；训练曲线、论文单模型/集成对照与差异分析 |
| 零样本/LoRA | PASS（理论深化+收益分解） | report.md §3.3–3.4、§5.2；模型架构图、LoRA 正确性转移分析 |
| 实验协议/指标 | PASS | report.md §3.5、§4.5；Norm-EM/层 A/层 B/官方 SymLG 定义与失败处理统一 |
| 官方 SymLG 结构 ExpRate | PASS（E1、E2、E2-B、E4-25 epoch3；gold-LaTeX 口径） | `results/summary/structural_exp_rate.json`、`e2_symlg.json`、`e2b_symlg.json`、`e4_25_symlg.json` |
| 主结果 | PASS | report.md §5；E1/E2/E2-AUX/E2-B/E4-25；含层 A/层 B/SymLG 综合对照、配对 CI、E4 epoch 敏感性与 E5 样例/CI 图 |
| 消融/鲁棒性 | PASS（含边界） | report.md §5.4–5.7；E5 200×7 完成；E4-25 探索性单臂完成（选中 epoch3：E1 60.08%/E2 78.37%/E2-B 71.43%）；E2-B 210 张完成（M1 17.62%/M2 60.00%/M3 73.33%） |
| 失败分析 | PASS（自动+人工复核 104/104，按既定单人方案） | report.md §6；E3 104 条人工复核 |
| 应用架构/界面/功能 | PASS | report.md §6；TikZ 分层架构与业务流程图、真实 Web 截图（含实验看板）与联调；Web 主界面仅含 M1/M2/M3 三个主模型 worker，辅助 seed7 BTTR 仅保留离线附录 |
| 局限与展望 | PASS | report.md §8 |
| 参考文献 | PASS | report.md §参考文献 |
| 复现附录 | PASS | report.md 附录 A/B（公开仓库与 README 复现索引）与附录 D（小组分工）；真实照片、M1/seed7 权重配置 Git LFS，M3/E4-25 adapter 不随仓库分发 |
| LaTeX 源码 | PASS | [docs/report/latex/](../report/latex/)；main.tex、refs.bib、sections/、figures/、build.sh、README |
| PDF 版 | PASS（LaTeX 排版；V3 终校） | [CogniVerse_技术报告.pdf](../report/CogniVerse_技术报告.pdf)；64 页 A4；XeLaTeX + latexmk + GB/T 7714；SHA256 `74aa554b6617b9dd5bcf163a20536b4c78ba9ae4b1f0a3b7593981ba3ec26794` |
| Word 版 | 暂不生成 | 旧版已归档至 `.cache/report_build/archive_v1/`，避免误交付 |
| PPT（10 分钟） | PASS | [CogniVerse_小组汇报.pptx](../report/CogniVerse_小组汇报.pptx)；15 页（含独立致谢封底），2 倍预览校对，含逐页演讲备注 |
| 逐页讲稿 | PASS | 已写入 PPT 备注区，并同步 [CogniVerse_小组汇报_讲稿.md](../report/CogniVerse_小组汇报_讲稿.md) |
| QA（≥8 问） | NOT_RUN | 待制作 |
| 最终验收清单 | NOT_RUN | 待制作 |

## 已核对的真实口径

- E1 官方 test：M1 28.57%、M2 52.31%、M3 62.15%（3,332 条/模型，层 A Norm-EM）。
- E2 490 实拍：M1 16.73%、M2 62.45%、M3 83.67%；seed7 附录 6.33%。
- E2 公式与 adapter train 重叠 459/490；E2 的数值反映训练分布内的受控照片识别。
- E2-B 210 条 test-only 照片已于 2026-12-14 导入（独立 data root、审计 PASS）并完成三模型评测：M1 17.62%、M2 60.00%、M3 73.33%；M3 比 E2 490 低 10.34 pp，但仍比 M2 高 13.33 pp（writer-cluster CI [10.00,16.19]）。详见 `docs/report/e2b_photo_test_210_results.md`。
- E1 官方 SymLG 结构 ExpRate 已完成（冻结预测、gold-LaTeX 口径）：M1/M2/M3 合并 29.09%/60.52%/63.79%，仅结构 46.97%/82.21%/83.83%；所有 Norm-EM 正确样本也都 SymLG 正确。详见 `docs/report/structural_exp_rate.md`；E2/E2-B 已补 SymLG（E4-25 选中 epoch3 补 SymLG），E5 仍只报告 Norm-EM；E5 已完成（200 条 test2019 × 7 条件）。
- E4-25 交付与统一评测（2026-12-17 交付、2026-12-18 完成分析）：交付包 31 文件校验全部通过，4 个 adapter 均 504 张量/33,030,144 参数，selected=epoch3；统一 val884 三 epoch 为 73.19%/74.66%/75.11%（仍按预先冻结规则选 epoch3）；选中 epoch3 层 A 为 E1 60.08%、E2 78.37%、E2-B 71.43%（SymLG 61.66%/78.37%/73.33%），高于 M2、低于 M3 参考线，E2-B 与 M3 差异 CI 含 0 但不能视为等价；epoch1 在 E1/E2-B 更高，仅作敏感性分析，不改选主结果。详见 [E4 整合与评测记录](../e4/E4_25_integration_report.md)。
- E5：M1 clean 25.5%，blur-heavy 3.5%、illumination-heavy 6.5%；M2 53.0–57.0%，M3 64.0–68.0%；M2/M3 所有条件 CI 含 0。
- E3：E1 长公式（≥20）M1/M2/M3 9.12%/38.39%/52.21%；E2 M3 writer 75.7–95.7%；按既定单人方案完成 104/104 人工复核；自动/人工完全一致 55/70，5 条 M2 被判为仅花括号/布局差异。
- M3 是小组一位成员独立训练并交付 adapter、由我们小组统一集成评测的 LoRA 模型；val884 被纳入其训练/验证/开发池，不用于评价 M3。
- V2 数据审计：BTTR val 507/884（57.35%）标签已在 train 出现（官方 test 仅 50/3,332=1.50%）；E2 长度后分层 M3−M2 增益 +20.69 pp，仍高于 E2-B 的 +13.33 pp。
- PPT 版式：封面改为浅色主视觉（左侧标题与信息、右侧手写公式→LaTeX 识别示例卡片，小号校徽）；第 14 页以总结为主并仅列 3 条简述局限，第 15 页为独立致谢封底。
- Web 模型集合：前端/后端配置与启动脚本仅保留主实验三个模型 M1 BTTR（127.0.0.1:8011）、M2 零样本（8012）、M3 LoRA（8013）；seed7 BTTR 不作为 Web 主模型（仅离线附录 AUX），避免与主结果混淆。

## 未完成/待办

1. 至少 8 个 QA（PPT 与逐页讲稿已完成）；
2. 最终验收清单、演示备份、README/结果索引最后核对（README 重构与 LFS 配置已完成，待公开仓库提交与空环境走查）；
3. E3 第二 reviewer/仲裁是可选扩展，不属于既定单人复核范围的交付阻塞项。

## 边界

- 本阶段完成报告优化与 LaTeX PDF 生成，没有重新训练、没有在 photo_test 上调参；旧 HTML/Word 版归档于 `.cache/report_build/archive_v1/`；
- 报告已整合 E1/E2/E2-B/E3/E4/E5、官方 SymLG、层 B 诊断、真实照片分布对比和 Web 内容，不再依赖其他 Markdown 文档；V1–V3 修改与核查分别见 `docs/report/优化与核查记录.md`、`docs/report/技术报告V2优化与核查记录.md` 与 `docs/report/技术报告V3优化与核查记录.md`；E4-25 交付整合与结果见 `docs/e4/E4_25_integration_report.md`；README 已重构为相对路径复现指南，真实照片与 M1/seed7 权重已配置 Git LFS，M3/E4-25 adapter 已取消追踪并加入 .gitignore（尚未完成推送）；
- 报告中所有实际数字可追溯到 `results/runs`、`results/summary` 和 `reports/phase*`。
