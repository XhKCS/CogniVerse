# Phase 7｜技术报告、PPT/讲稿与最终验收

日期 2026-12-12 至 2026-12-13。范围：按课程 PDF 三项交付和 Phase 7 提示词，先完成技术报告 Markdown 初稿；PPT、逐页讲稿、QA、Word/PDF 版和最终验收尚未生成。

## 状态总览

| 项目 | 状态 | 产物/证据 |
| --- | --- | --- |
| 交付物要求核查 | PASS | 课程 PDF 第 1–6 页；Phase 7 prompt；SRS |
| 技术报告 Markdown | PASS（初稿） | [docs/report/report.md](../report/report.md) |
| 摘要/关键词/背景/意义 | PASS | report.md §摘要、§1 |
| 现有产品调研 | PASS（文档核查） | report.md §2；Mathpix/MyScript/OneNote/HTN |
| 相关工作 | PASS | report.md §3；BTTR/CROHME/Qwen3-VL/Uni-MuMER |
| 数据与实拍 | PASS（含边界） | report.md §4；CROHME、490 实拍、210 test-only |
| BTTR 方法/复现 | PASS | report.md §5.1、§7.1 |
| 零样本/LoRA | PASS（外部 adapter 说明） | report.md §5.2–5.3；§7 |
| 实验协议/指标 | PASS | report.md §6；Norm-EM/官方结构区别 |
| 主结果 | PASS | report.md §7；E1/E2/E2-AUX |
| 消融/鲁棒性 | PASS（含边界） | report.md §8.1；E5 200×7 完成；E4 BLOCKED、E2-B 未采 |
| 失败分析 | PARTIAL | report.md §9；E3 人工复核待补 |
| 应用架构/界面/功能 | PASS | report.md §10；Web 截图与联调 |
| 局限与展望 | PASS | report.md §11 |
| 参考文献 | PASS | report.md §参考文献 |
| 复现附录 | PASS | report.md 附录 A |
| Word/PDF 版 | NOT_RUN | 待排版 |
| PPT（10 分钟） | NOT_RUN | 待制作 |
| 逐页讲稿 | NOT_RUN | 待制作 |
| QA（≥8 问） | NOT_RUN | 待制作 |
| 最终验收清单 | NOT_RUN | 待制作；report.md 附录 B 为初版 |

## 已核对的真实口径

- E1 官方 test：M1 28.57%、M2 52.31%、M3 62.15%（3,332 条/模型，层 A Norm-EM）。
- E2 490 实拍：M1 16.73%、M2 62.45%、M3 83.67%；seed7 附录 6.33%。
- E2 公式与 adapter train 重叠 459/490；不能当作未见公式泛化。
- 210 条 test-only 清单已生成，但照片/模型结果 `NOT_RUN`。
- 官方结构 ExpRate `NOT_RUN`；E4 `BLOCKED`；E5 已完成（200 条 test2019 × 7 条件）。
- E5：M1 clean 25.5%，blur-heavy 3.5%、illumination-heavy 6.5%；M2 53.0–57.0%，M3 64.0–68.0%；M2/M3 所有条件 CI 含 0。
- M3 是同伴外部 adapter，非本仓库训练；val884 被污染。

## 未完成/待办

1. 采集 210 条 test-only 照片，冻结独立 manifest，完成 E2-B；
2. E3 人工复核：LoRA 80、零样本 184、BTTR 408、seed7 459 条错误；
3. 官方结构 ExpRate（SymLG）；E5 已完成，见 `docs/report/e5_degradation_results.md`；
4. 技术报告 Word/PDF 排版；
5. 10 分钟 PPT（约 12–14 页）、逐页讲稿（约 10 分钟）、至少 8 个 QA；
6. 最终验收清单、演示备份、README/结果索引最后核对。

## 边界

- 本阶段只写报告/整理证据，没有重新训练、没有在 photo_test 上调参；
- 未生成的文件一律标 `NOT_RUN`，不冒充已交付；
- 报告中所有实际数字可追溯到 `results/runs`、`results/summary` 和 `reports/phase*`。
