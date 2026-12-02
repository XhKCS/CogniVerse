# ADR 006：Markdown 笔记与多区域裁剪

日期 2026-12-01。状态：已采用。补充 [ADR 005](005-web-app-architecture.md)。

## 背景

Phase 6 初版把笔记实现为“公式条目列表”：`note_items` 每行一个 LaTeX，前端只能编辑公式，不能写普通笔记。这不符合真实笔记软件的使用方式——用户需要标题、段落、列表、代码、表格、公式混合的 Markdown。同时，上传图片往往包含多个公式或无关内容；整图识别会被无关笔画干扰。用户要求：

1. 上传后可在图片中框选多个区域，每个区域单独识别；
2. 笔记必须能真实创建、编辑、渲染、导出任意 Markdown 内容；
3. 编辑器“插入 → 公式”提供“插入公式块”和“上传图片识别公式”。

## 决策

### 1. `notes.content_md` 成为笔记正文的唯一来源

- `notes` 增加 `content_md TEXT NOT NULL DEFAULT ''`；标题仍是 `name`。
- 旧数据库迁移到 schema v2：自动加列，并把旧 `note_items` 按顺序回填成 `$$...$$` 公式块。迁移只在 `user_version < 2` 时执行，避免每次启动覆盖用户后来清空的笔记。
- `note_items` 表保留作为旧接口兼容；`POST /notes/{id}/items` 仍会追加到 `content_md`，但前端不再读取它。新笔记的公式直接写在 Markdown 正文里，不依赖条目表。
- 笔记 API：`POST /notes` 接受 `content_md`；`PATCH /notes/{id}` 接受 `name`/`content_md`；`GET` 返回正文；导出以正文为准。

### 2. Markdown 渲染：marked + DOMPurify + KaTeX

- 前端使用 `marked` 解析 GFM，`DOMPurify` 清洗 HTML，KaTeX 渲染 `$...$`、`$$...$$`、`\(...\)`、`\[...\]`。
- 数学片段在 Markdown 解析前提取、在清洗后回填为 KaTeX；代码块/行内代码中的 `$` 不当作公式。
- 禁止 `script/iframe/object/embed/form/input/textarea/button` 和事件属性；KaTeX `trust=false`。原始 HTML 不会执行。
- 图片只允许同源 `/api/v1/images/...` 或 `data:image/`；外部图片标签会被移除，避免浏览器向第三方发起请求。
- 代码块使用 `highlight.js` 11.12.0；注册 Java、Python、C、C++、JavaScript、TypeScript、JSON、bash，并映射 `js/ts/sh/c++` 等别名。高亮是展示层，不做语法校验。
- 不引入 `react-markdown`/`rehype-katex`，因为 `rehype-katex` 依赖 KaTeX 0.16，而项目已锁定 0.19.1；混用两个 KaTeX 版本会导致样式/行为不一致。
- 正文最大 200,000 字符；后端只存文本，不执行 LaTeX 或 HTML。

### 3. 多区域裁剪在浏览器完成

- 上传图片在 `crop-stage` 中显示，用户拖拽得到多个归一化矩形；矩形只保存在前端状态。
- 每个区域用 Canvas `drawImage` 裁剪成 PNG（白底），再走既有 `POST /images` → `POST /recognitions` → 轮询流程；区域按顺序逐个识别，某区域失败不影响其他区域。
- 不新增服务端裁剪 API：避免把任意坐标/路径带入后端，也避免额外原图存储；前端上传的只是裁剪后的 PNG。
- 未框选任何区域时，整图作为唯一区域，保持旧行为；“全图”按钮显式生成整图区域，“清空框选”恢复整图模式。
- 裁剪区工具栏支持 `50%–400%` 缩放、复位和“框选/拖动”模式切换；缩放只改变显示尺寸，框选坐标仍是相对原图的归一化坐标。放大后拖动画布可查看细节，避免小字/密集公式在缩放后看不清而框选不准。
- 识别结果仍保留逐模型原始输出、时延、错误码；用户可选择某个模型的 LaTeX 插入笔记。

### 4. “插入”菜单

- 公式：
  - “插入公式块”：在光标处插入 `$$ ... $$` 预设块，光标落在块内；
  - “上传图片识别公式”：打开公式面板的文件选择；识别完成后每个结果有“插入到笔记”，在光标处插入 `$$\n<latex>\n$$`。
- 内容：
  - “插入图片”：选择本地 PNG/JPEG/WebP，走既有 `/api/v1/images` 上传，插入 Markdown 图片引用，路径为 `/api/v1/images/<id>`；预览只渲染同源图片；
  - “插入表格”：弹框选择行数/列数（行数含表头），生成对应 Markdown 表格；
  - “插入代码块”：语言下拉第一项“默认（自动高亮）”，另有 Java/Python/C/C++/JavaScript/TypeScript/JSON/bash；插入带语言围栏的代码块，预览使用 highlight.js 高亮，用户也可直接改围栏语言切换。
- 插入只写 Markdown 正文；模型预测仍保留在 `jobs/predictions`，不会因用户编辑而改写实验记录。
- 编辑与预览分栏；预览与编辑使用同样的满宽面板；自动保存 1.2 秒防抖，Ctrl+S 立即保存；切换笔记前先保存。

### 5. 导出

- `.md`：导出 `content_md` 原文，只加一行 HTML 注释元数据；不强行改写用户标题/结构。
- `.tex`：对 Markdown 子集做 best-effort 转换（标题、段落、列表、引用、代码块、行内/块公式、粗体/斜体/链接），并转义 `% & # _ { }` 等；不是完整 Pandoc 替代品。

## 后果

- 旧笔记通过迁移保留公式；新笔记不再受“只能公式”限制。
- 浏览器需要 Canvas/ImageBitmap；超大图片的裁剪在客户端进行，移动端可能较慢。
- 缩放/拖动是纯前端显示变换；裁剪仍用原图 + 归一化矩形，不改变上传内容或模型输入契约。
- 多区域识别是串行的，总时延随区域数增加；这是为了不与单 GPU worker 的串行锁冲突。
- Markdown 预览不允许外部图片标签，避免浏览器向第三方发起请求；通过“插入图片”上传的本机图片会渲染。
- 图片引用检查：若 `notes.content_md` 含 `/api/v1/images/<id>`，删除该图片返回 409，避免笔记图片失效。
- 插入图片上传期间，编辑器顶部显示“正在上传图片…”，预览区显示带转圈的空图片占位；上传完成后占位被真实图片替换。
- 90° 旋转仍未实现（FR-02 只完成裁剪部分）；实验看板前端仍未实现。
- 旧 `note_items` 的 PATCH/DELETE 不会反向同步 `content_md`；前端已不使用这些接口，仅保留兼容。
- 笔记正文是应用数据，不是实验 ground truth；评测仍读 `results/runs/*/predictions.jsonl`。

## 备选方案

- **服务端裁剪 API**：需要额外的坐标校验、原图访问控制和更多存储；客户端 Canvas 已足够，且不改变模型输入契约。
- **富文本编辑器（ProseMirror/TipTap）**：交互更强，但 Markdown 导出/公式/测试成本高；课程交付优先 Markdown 纯文本。
- **react-markdown + rehype-katex**：生态成熟，但与锁定的 KaTeX 0.19.1 版本冲突；见上。
- **继续用 note_items 作为笔记模型**：无法支持任意 Markdown，直接违背本次需求。
