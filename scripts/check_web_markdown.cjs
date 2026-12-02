#!/usr/bin/env node
/* Verify arbitrary Markdown rendering, math, sanitization and .md export. */
const fs = require('node:fs');
const {chromium} = require('playwright');

function arg(name, fallback) {
  const index = process.argv.indexOf(`--${name}`);
  return index >= 0 ? process.argv[index + 1] : fallback;
}

async function main() {
  const url = arg('url', 'http://127.0.0.1:8110');
  const chrome = arg(
    'chrome',
    `${process.env.HOME}/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome`,
  );
  const browser = await chromium.launch({
    executablePath: chrome,
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const page = await browser.newPage({viewport: {width: 1600, height: 1100}});
  const consoleErrors = [];
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text());
  });
  page.on('pageerror', (error) => consoleErrors.push(String(error)));
  await page.goto(url, {waitUntil: 'networkidle'});
  await page.waitForSelector('.note-editor');

  const noteName = `Markdown 渲染测试 ${Date.now()}`;
  await page.locator('.note-create input').fill(noteName);
  await page.getByRole('button', {name: '新建'}).click();
  await page.waitForFunction(
    (name) => document.querySelector('.note-title-input')?.value === name,
    noteName,
    {timeout: 10000},
  );

  const markdown = `# 一级标题

**粗体**、*斜体*、\`行内代码\` 和行内公式 $x_i^2$。

## 列表

- 第一项
- 第二项

## 表格

| 符号 | 含义 |
| --- | --- |
| $\\alpha$ | 角度 |

> 引用块：任意笔记内容。

\`\`\`python
print("hello")
\`\`\`

$$
\\sum_{i=1}^{n} a_i
$$

<script>window.__xss = true</script>
`;
  await page.locator('.markdown-editor').fill(markdown);
  await page.waitForTimeout(1500);

  const checks = {
    table: await page.locator('.markdown-body table').count(),
    code: await page.locator('.markdown-body pre code').count(),
    quote: await page.locator('.markdown-body blockquote').count(),
    bold: await page.locator('.markdown-body strong').count(),
    inline_math: await page.locator('.markdown-body .md-math-inline').count(),
    block_math: await page.locator('.markdown-body .md-math-block').count(),
    script: await page.locator('.markdown-body script').count(),
    xss_flag: await page.evaluate(() => Boolean(window.__xss)),
  };
  await page.getByRole('button', {name: '保存'}).click();
  await page.waitForFunction(
    () => document.querySelector('.save-state')?.textContent?.includes('已保存'),
    null,
    {timeout: 10000},
  );

  const downloadPromise = page.waitForEvent('download', {timeout: 20000}).catch(() => null);
  await page.getByRole('button', {name: '导出 .md'}).click();
  const download = await downloadPromise;
  const filePath = download ? await download.path() : null;
  if (download && filePath) fs.copyFileSync(filePath, 'reports/phase6/markdown-note.md');
  const exported = fs.existsSync('reports/phase6/markdown-note.md')
    ? fs.readFileSync('reports/phase6/markdown-note.md', 'utf8')
    : '';
  await page.screenshot({path: 'reports/phase6/web-markdown.png', fullPage: true});

  const payload = {
    checks,
    exported_has_table: exported.includes('| 符号 | 含义 |'),
    exported_has_script: exported.includes('<script>'),
    consoleErrors,
  };
  fs.writeFileSync(
    'reports/phase6/markdown-result.json',
    `${JSON.stringify(payload, null, 2)}\n`,
  );
  console.log(JSON.stringify(payload, null, 2));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
