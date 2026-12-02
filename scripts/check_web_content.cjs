#!/usr/bin/env node
/* Verify insert menu (image/table/code), language highlighting and preview width. */
const fs = require('node:fs');
const {chromium} = require('playwright');

function arg(name, fallback) {
  const index = process.argv.indexOf(`--${name}`);
  return index >= 0 ? process.argv[index + 1] : fallback;
}

const LANGUAGES = ['java', 'python', 'c', 'cpp', 'javascript', 'typescript', 'json', 'bash'];
const SAMPLES = {
  java: 'public class Main {\n  public static void main(String[] args) {\n    System.out.println("hi");\n  }\n}',
  python: 'def add(a, b):\n    return a + b\n\nprint(add(1, 2))',
  c: '#include <stdio.h>\nint main(void) {\n  printf("hi\\n");\n  return 0;\n}',
  cpp: '#include <iostream>\nint main() {\n  std::cout << "hi" << std::endl;\n}',
  javascript: 'const add = (a, b) => a + b;\nconsole.log(add(1, 2));',
  typescript: 'const n: number = 1;\ninterface Row { id: string; n: number }\nconst row: Row = {id: "a", n};',
  json: '{"name": "CogniVerse", "ok": true, "count": 3}',
  bash: 'for f in *.png; do\n  echo "$f"\ndone',
};

async function main() {
  const url = arg('url', 'http://127.0.0.1:8110');
  const image = arg('image', 'reports/phase6/multi-formula-input.png');
  const chrome = arg(
    'chrome',
    `${process.env.HOME}/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome`,
  );
  const browser = await chromium.launch({
    executablePath: chrome,
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const page = await browser.newPage({viewport: {width: 1600, height: 1150}});
  const consoleErrors = [];
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text());
  });
  page.on('pageerror', (error) => consoleErrors.push(String(error)));
  await page.goto(url, {waitUntil: 'networkidle'});
  await page.waitForSelector('.note-editor');

  const noteName = `内容插入测试 ${Date.now()}`;
  await page.locator('.note-create input').fill(noteName);
  await page.getByRole('button', {name: '新建'}).click();
  await page.waitForFunction(
    (name) => document.querySelector('.note-title-input')?.value === name,
    noteName,
    {timeout: 10000},
  );
  const editor = page.locator('.markdown-editor');

  // Preview should use the same full width as edit.
  await page.getByRole('button', {name: '编辑'}).click();
  const editBox = await editor.boundingBox();
  await page.getByRole('button', {name: '预览'}).click();
  const previewBox = await page.locator('.markdown-pane').boundingBox();
  await page.getByRole('button', {name: '分栏'}).click();
  const widths = {
    edit: editBox?.width ?? 0,
    preview: previewBox?.width ?? 0,
    equal: Math.abs((editBox?.width ?? 0) - (previewBox?.width ?? 0)) < 2,
  };

  // Menu presence.
  await page.getByRole('button', {name: '插入 ▾'}).click();
  const menuText = await page.locator('.insert-menu').innerText();
  const options = {
    image: menuText.includes('插入图片'),
    table: menuText.includes('插入表格'),
    code: menuText.includes('插入代码块'),
  };
  const languageValues = await page.locator('.insert-code select option').evaluateAll((nodes) =>
    nodes.map((node) => node.value),
  );

  // Default code block (empty language) first.
  await page.locator('.insert-code select').selectOption('');
  await page.locator('.insert-code .button').click();
  await page.waitForFunction(
    () => (document.querySelector('.markdown-editor')?.value ?? '').includes('```\n\n```'),
    null,
    {timeout: 10000},
  );
  const defaultCodeInserted = true;
  await editor.click();
  await page.keyboard.press('Control+End');

  // Insert a Python code block from the menu.
  await page.getByRole('button', {name: '插入 ▾'}).click();
  await page.locator('.insert-code select').selectOption('python');
  await page.locator('.insert-code .button').click();
  await page.waitForFunction(
    () => (document.querySelector('.markdown-editor')?.value ?? '').includes('```python'),
    null,
    {timeout: 10000},
  );
  const menuCodeInserted = true;
  await editor.click();
  await page.keyboard.press('Control+End');

  // Insert a table through the row/column dialog.
  await page.getByRole('button', {name: '插入 ▾'}).click();
  await page.getByRole('menuitem', {name: /插入表格/}).click();
  await page.waitForSelector('.modal', {timeout: 10000});
  const numberInputs = page.locator('.table-picker input[type=number]');
  await numberInputs.nth(0).fill('4');
  await numberInputs.nth(1).fill('5');
  await page.screenshot({path: 'reports/phase6/web-table-modal.png', fullPage: true});
  await page.getByRole('button', {name: /插入 4×5 表格/}).click();
  await page.waitForFunction(
    () => (document.querySelector('.markdown-editor')?.value ?? '').includes('| 列 5 |'),
    null,
    {timeout: 10000},
  );
  const menuTableInserted = true;
  const tableValue = await editor.inputValue();
  const tablePipeLines = tableValue.split('\n').filter((line) => line.startsWith('|')).length;
  await editor.click();
  await page.keyboard.press('Control+End');

  // Insert an image through the file chooser, with a delayed upload so the
  // preview spinner is observable.
  await page.route('**/api/v1/images', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await route.continue();
  });
  await page.getByRole('button', {name: '插入 ▾'}).click();
  const chooserPromise = page.waitForEvent('filechooser', {timeout: 10000});
  await page.getByRole('menuitem', {name: /插入图片/}).click();
  const chooser = await chooserPromise;
  await chooser.setFiles(image);
  await page.waitForSelector('.image-upload-placeholder', {timeout: 5000});
  const uploadPlaceholderVisible = true;
  await page.screenshot({path: 'reports/phase6/web-uploading.png', fullPage: true});
  await page.waitForFunction(
    () => (document.querySelector('.markdown-editor')?.value ?? '').includes('/api/v1/images/'),
    null,
    {timeout: 30000},
  );
  await page.unroute('**/api/v1/images');
  await page.locator('.markdown-body img').scrollIntoViewIfNeeded();
  await page.waitForFunction(
    () => {
      const image = document.querySelector('.markdown-body img');
      return Boolean(image && image.complete && image.naturalWidth > 0);
    },
    null,
    {timeout: 30000},
  );
  const insertedContent = await editor.inputValue();
  const imageMatch = insertedContent.match(/!\[[^\]]*\]\((\/api\/v1\/images\/[^)]+)\)/);
  const imageSrc = imageMatch ? imageMatch[1] : null;

  // Full content: table, image, and all eight fenced languages.
  const fences = LANGUAGES.map(
    (language) => `## ${language}\n\n\`\`\`${language}\n${SAMPLES[language]}\n\`\`\``,
  ).join('\n\n');
  const defaultFence = '## default\n\n```\nconst x = 1;\n```';
  const markdown = `# 内容插入与高亮测试\n\n| 语言 | 用途 |\n| --- | --- |\n| Java | 后端 |\n\n![图片](${imageSrc})\n\n${fences}\n\n${defaultFence}\n`;
  await editor.fill(markdown);
  await page.waitForTimeout(1800);
  await page.getByRole('button', {name: '保存'}).click();
  await page.waitForFunction(
    () => document.querySelector('.save-state')?.textContent?.includes('已保存'),
    null,
    {timeout: 10000},
  );

  const codeChecks = await page.locator('.markdown-body pre code').evaluateAll((nodes) =>
    nodes.map((node) => ({
      className: node.className,
      spans: node.querySelectorAll('span').length,
      html: node.innerHTML.slice(0, 200),
    })),
  );
  const tableCount = await page.locator('.markdown-body table').count();
  const imageCount = await page.locator('.markdown-body img').count();
  await editor.evaluate((element) => {
    element.scrollTop = 0;
  });
  await page.locator('.markdown-pane').evaluate((element) => {
    element.scrollTop = 0;
  });
  await page.screenshot({path: 'reports/phase6/web-content.png', fullPage: true});

  const payload = {
    widths,
    options,
    languageValues,
    menuCodeInserted,
    defaultCodeInserted,
    menuTableInserted,
    tablePipeLines,
    uploadPlaceholderVisible,
    imageSrc,
    tableCount,
    imageCount,
    codeBlocks: codeChecks.length,
    highlighted: codeChecks.filter((row) => row.className.includes('hljs') && row.spans > 0).length,
    languages: codeChecks.map((row) => row.className),
    consoleErrors,
  };
  fs.writeFileSync(
    'reports/phase6/content-insert-result.json',
    `${JSON.stringify(payload, null, 2)}\n`,
  );
  console.log(JSON.stringify(payload, null, 2));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
