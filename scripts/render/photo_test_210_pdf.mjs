#!/usr/bin/env node
/* Render the 210-formula test-only prompt list to a print-ready HTML/PDF.
 *
 * The Markdown file is the editable source.  This script uses the repository's
 * pinned KaTeX to pre-render every formula, then Chromium prints the static
 * HTML to docs/photo_test_testonly_210.html.  No network is used.
 */
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import katex from '../../app/frontend/node_modules/katex/dist/katex.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../..');
const payload = JSON.parse(
  fs.readFileSync(path.join(root, 'data/photo_test/testonly_210/formulas.json'), 'utf8'),
);
const dist = path.join(root, 'app/frontend/node_modules/katex/dist');
const css = fs.readFileSync(path.join(dist, 'katex.min.css'), 'utf8');

function esc(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

const formulas = payload.formulas.map((row) => ({
  ...row,
  html: katex.renderToString(row.latex, {
    displayMode: true,
    throwOnError: true,
    trust: false,
    strict: 'error',
    maxExpand: 1000,
    maxSize: 20,
  }),
}));

const groups = [];
for (let member = 1; member <= 7; member += 1) {
  const start = (member - 1) * 30 + 1;
  groups.push({
    member,
    start,
    end: start + 29,
    rows: formulas.filter((row) => row.member === member),
  });
}

const rows = groups
  .map(
    (group) => `
  <section class="member">
    <h2>组员 ${group.member} · 编号 ${group.start}–${group.end} · 30 条</h2>
    ${group.rows
      .map(
        (row) => `
      <article class="formula">
        <div class="num">${row.number}</div>
        <div class="body">
          <div class="math">${row.html}</div>
          <div class="meta">${esc(row.category)} · ${esc(row.tags.join(' / ') || 'plain')} · 文件名 <code>${row.number}.png</code></div>
        </div>
      </article>`,
      )
      .join('')}
  </section>`,
  )
  .join('');

const html = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CogniVerse test-only photo_test 210 条公式清单</title>
<base href="${pathToFileURL(dist).href}/">
<link rel="stylesheet" href="katex.min.css">
<style>
  ${css}
  @page { size: A4; margin: 14mm 15mm 16mm; }
  :root { color: #1f1f1d; }
  body {
    margin: 0;
    font-family: "Noto Sans SC", "Noto Sans CJK SC", "Source Han Sans SC", sans-serif;
    font-size: 10.5pt;
    line-height: 1.45;
  }
  h1 { font-size: 22pt; margin: 0 0 4mm; }
  h2 {
    font-size: 14pt;
    margin: 0 0 4mm;
    padding: 2.5mm 0 1.5mm;
    border-bottom: 1.2px solid #222;
    break-after: avoid;
  }
  .cover { break-after: page; padding-top: 8mm; }
  .cover p { margin: 2mm 0; max-width: 165mm; }
  .cover ul { margin: 2mm 0 2mm 5mm; padding: 0; }
  .cover li { margin: 1.2mm 0; }
  .member { margin-top: 2mm; }
  .formula {
    display: grid;
    grid-template-columns: 14mm minmax(0, 1fr);
    gap: 2mm;
    align-items: start;
    padding: 2.4mm 0;
    border-bottom: 0.5px solid #ddd7ca;
    break-inside: avoid;
  }
  .num {
    font-size: 12pt;
    font-weight: 700;
    color: #1f5f8b;
    text-align: right;
    padding-top: 1mm;
  }
  .math { overflow: hidden; min-height: 8mm; }
  .math .katex-display { margin: 0.3mm 0; text-align: left; }
  .math .katex { font-size: 1.25rem; }
  .meta { color: #6b675f; font-size: 8.5pt; margin-top: 0.8mm; }
  code { font-family: "JetBrains Mono", Consolas, monospace; font-size: 8.5pt; }
  .tip { border-left: 3px solid #1f5f8b; padding-left: 3mm; color: #4d4a44; }
</style>
</head>
<body>
  <section class="cover">
    <h1>CogniVerse test-only photo_test · 210 条公式清单</h1>
    <p class="tip">每条公式拍一张照片，照片文件名必须使用公式编号（如 <code>47.png</code>）。
    本 PDF 与 <code>docs/photo_test_testonly_210.md</code>、<code>data/photo_test/testonly_210/formulas.json</code> 同源。
    公式来自 CROHME 官方 test 标签，按结构 shape 去重，并排除 adapter/本仓库训练池；没有使用官方 test 图片。</p>
    <ul>
      <li>白纸、黑笔；一张照片只写一条公式；不要把题号写在照片里。</li>
      <li>公式完整入镜，四周留少量白边；正面拍摄，光线均匀，避免手影、反光和明显透视。</li>
      <li>按公式原样书写，保留分式、上下标、根号、积分上下限等结构；不要自行化简或改题。</li>
      <li>每人 30 条，收齐后打成 <code>member1.zip</code> … <code>member7.zip</code>。</li>
      <li>本清单共 210 条单行公式；矩阵/多行已过滤；仅用于补充测试，不用于训练或调参。</li>
    </ul>
    <p>组员分工：1–30 / 31–60 / 61–90 / 91–120 / 121–150 / 151–180 / 181–210。</p>
  </section>
  ${rows}
</body>
</html>`;

const htmlPath = path.join(root, 'docs/photo_test_testonly_210.html');
fs.writeFileSync(htmlPath, html, 'utf8');
console.log(JSON.stringify({html: htmlPath, formulas: formulas.length}, null, 2));
