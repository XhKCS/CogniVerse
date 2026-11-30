# CogniVerse 需求与相关工作调研

核查日期 2026-11-30。依据老师的选题 PDF 第 1、2、5 页、项目实验方案和 SRS。产品功能按官网文档核实，未实测准确率或离线行为。

## 场景与目标

学生、教师和助教需要把纸上的分式、上下标、根号和嵌套结构录入笔记或讲义。单图工作流为上传或手动裁剪 → 识别 → 编辑和预览 → 复制或导出。转写应保留原式，用户可校对并另存编辑结果。报告会比较 BTTR、同一 Qwen3-VL 的零样本与 LoRA 三条路线，并单列纸面实拍，检查分式范围、上下标附着与视觉退化带来的错误。

| 产品 | 手写输入与导出 | 运行方式 | 对课程场景的限制与启发 |
| --- | --- | --- | --- |
| Mathpix Snip | 公开支持拍照、截图和现场手写。可复制 LaTeX，也支持可编辑文档导出 | Web、桌面和移动客户端；以 Snip 与云端 OCR 产品使用流程为主，离线识别待验证 | 对标纸面识别和复制/导出。官网文档未提供固定数据协议下的三模型并列实验。[Snip 概述](https://website.mathpix.com/docs/snip/overview) · [图像转换](https://website.mathpix.com/image-conversion) |
| MyScript Notes（原 Nebo） | 笔记中用触控笔书写、选中并转换为数学对象，可复制 LaTeX | iOS / Android 笔记应用，可同步；端侧识别行为待实测 | 其文档中的数学识别流程使用笔迹，纸面照片公式识别未核实。借鉴放入笔记、选择与复制公式的交互。[数学对象与 LaTeX 官方说明](https://help.myscript.com/notes/create-content/math/) |
| Microsoft OneNote / Office Ink to Math | 从数字笔或触控手写生成可编辑 Office 公式；官方该流程输出为应用内公式，直接纯 LaTeX 导出待核查 | Windows 原生 Office / OneNote 工作流；具体功能随客户端而异 | 纸面照片上传识别与纯文本 LaTeX 导出在这一流程中缺少官方证据。借鉴原始书写和转换结果的校对体验。[微软 Ink to Math 支持文档](https://support.microsoft.com/en-us/onenote/convert-your-ink-to-shapes-and-math-equations) |

课程链接的原始项目 HTN 描述将手写证明或笔记转换成经整理的 LaTeX 和讲义的 3D 教室。该流程提供场景参考。CogniVerse 聚焦无需账号的本地公式录入、可编辑结果和同图模型对比。[HTN 上游 README](https://github.com/Lawliet7129/HTN)

## 研究与数据

- **BTTR**。Zhao 等，ICDAR 2021。使用 CNN 编码公式图像，以共享 Transformer decoder 做 L2R/R2L 训练，推理时对两方向候选交叉评分。课程复现保留实现，以内部验证集选择模型。[论文](https://arxiv.org/abs/2105.02412) · [官方代码](https://github.com/Green-Wood/BTTR)
- **CROHME**。竞赛提供手写笔迹轨迹及结构标注。课程三模型使用 BTTR 转成离线图像的预处理版本。真实纸面照片独立评价域差异，结构指标如需复现应校验官方对象图与映射覆盖率。[竞赛组织者资料](https://mouchere-h.univ-nantes.io/home-page/projects/CROHME/) · [2014 论文](https://www.cs.rit.edu/~rlaz/files/Crohme2014FinalVersion.pdf) · [2016 论文](https://www.cs.rit.edu/~rlaz/files/icfhr_crohme2016.pdf) · [2019 论文](https://www.cs.rit.edu/~rlaz/files/CROHME%2BTFD%E2%80%932019.pdf)
- **Uni-MuMER**。Li 等，NeurIPS 2025。用树结构推理、易错符号学习和符号计数对 VLM 全量微调。可参考其空间关系和近形符号错误分类，本项目的主对照仍是同一 Qwen3-VL 在零样本与 LoRA SFT 下的转写表现。[NeurIPS 论文](https://proceedings.neurips.cc/paper_files/paper/2025/hash/bb992de895e886c2be79985835cb0ea4-Abstract-Conference.html) · [作者代码](https://github.com/BFlameSwift/Uni-MuMER)
- **Qwen3-VL**。通用图文模型，支持图像与可变视觉 token 数。官方通用视觉基准可以帮助选型，手写公式复写效果按本课程数据独立测量。[技术报告](https://arxiv.org/abs/2511.21631) · [模型卡](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct)
