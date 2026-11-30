# ADR 004｜CROHME 冻结划分与可比较的项目指标

日期 2026-11-30。适用于 Phase 1 建立的 `crohme-bttr-v1`。

- 官方 InkML `writer` 变量覆盖了 BTTR 图片的一部分。按原始子语料和该字段分组，未知 writer 的样本以确定性长度分层处理。原始 ID、像素或字节精确相同的训练样本保持同组，三年度测试各自保留。数据分析、预览和确定性重建均以相同指纹串联。[数据契约](../data_contract.md)
- 统一使用白底黑字 canonical PNG，BTTR adapter 按上游输入极性转回灰度亮字。VLM 两种方法共用 HF processor、视觉预处理、提示与贪心生成。模型输出经同一 LaTeX 分词和 Node 渲染流程进入指标，保留原文与失败行。[数据契约](../data_contract.md)
- 新建 cv-eval 隔离 Python 数据和指标依赖。nvm 安装在项目缓存中，KaTeX 采用未来前端与当前离线 CLI 共用的同一 JS 模块和锁文件。[前端渲染模块](../../app/frontend/src/math/renderer.mjs)
- 阶段 GPU 验证沿用 Phase 0 的 BTTR 一步 checkpoint 与 Qwen 两步 adapter，固定相同两张内部 val 图及数据指纹。正式训练与评测等后续阶段入口。实际命令及阶段状态见 [Phase 1 报告](../progress/phase1.md)。
