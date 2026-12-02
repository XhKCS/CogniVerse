#!/usr/bin/env node
/* Real browser test: Markdown note + three crop regions + recognition + insert. */
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');

function arg(name, fallback) {
  const index = process.argv.indexOf(`--${name}`);
  return index >= 0 ? process.argv[index + 1] : fallback;
}

async function main() {
  const url = arg('url', 'http://127.0.0.1:8110');
  const image = arg('image', 'reports/phase6/multi-formula-input.png');
  const boxesFile = arg('boxes', 'reports/phase6/multi-formula-boxes.json');
  const output = arg('output', 'reports/phase6/web-multicrop.png');
  const chrome = arg(
    'chrome',
    `${process.env.HOME}/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome`,
  );
  const boxes = JSON.parse(fs.readFileSync(boxesFile, 'utf8')).boxes;
  fs.mkdirSync(path.dirname(output), {recursive: true});

  const browser = await chromium.launch({
    executablePath: chrome,
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const context = await browser.newContext({viewport: {width: 1600, height: 1100}});
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], {
    origin: new URL(url).origin,
  });
  const page = await context.newPage();
  const consoleErrors = [];
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text());
  });
  page.on('pageerror', (error) => consoleErrors.push(String(error)));

  await page.goto(url, {waitUntil: 'networkidle'});
  await page.waitForSelector('.note-editor');
  await page.waitForSelector('.formula-panel');
  await page.waitForFunction(
    () => document.querySelectorAll('.model-option:not(.disabled)').length > 0,
    null,
    {timeout: 60000},
  );

  // Create a normal Markdown note first. Use a unique name so the wait cannot
  // be satisfied by an older note with the same title.
  const noteName = `多公式 Markdown 笔记 ${Date.now()}`;
  await page.locator('.note-create input').fill(noteName);
  await page.getByRole('button', {name: '新建'}).click();
  await page.waitForFunction(
    (name) => document.querySelector('.note-title-input')?.value === name,
    noteName,
    {timeout: 10000},
  );
  const editor = page.locator('.markdown-editor');
  await editor.fill(
    '# 多公式识别测试\n\n这张图里包含三个独立公式，我在图中分别框选后逐个识别：\n\n1. 第一行\n2. 第二行\n3. 第三行\n\n---\n',
  );
  await page.waitForTimeout(1500);

  await page.locator('.formula-panel input[type=file]').setInputFiles(image);
  await page.waitForSelector('.crop-stage');
  const stage = page.locator('.crop-stage');
  const box = await stage.boundingBox();
  if (!box) throw new Error('crop stage has no box');
  for (const region of boxes) {
    const x = box.x + region.nx * box.width;
    const y = box.y + region.ny * box.height;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + region.nw * box.width, y + region.nh * box.height, {steps: 6});
    await page.mouse.up();
    await page.waitForTimeout(150);
  }
  const regionCount = await page.locator('.crop-rect').count();
  if (regionCount !== boxes.length) {
    throw new Error(`expected ${boxes.length} regions, got ${regionCount}`);
  }

  await page.getByRole('button', {name: /识别 3 个区域/}).click();
  await page.waitForSelector('.region-result', {timeout: 30000});
  await page.waitForFunction(
    () => {
      const results = [...document.querySelectorAll('.region-result')];
      return (
        results.length === 3 &&
        results.every((row) => row.querySelector('.result-card') && !row.querySelector('.badge.info'))
      );
    },
    null,
    {timeout: 300000},
  );

  const results = [];
  for (const row of await page.locator('.region-result').all()) {
    const header = await row.locator(':scope > header').innerText();
    const cards = [];
    for (const card of await row.locator('.result-card').all()) {
      const label = await card.locator('h3').innerText();
      const badge = await card.locator('.badge').first().innerText();
      const textarea = card.locator('textarea');
      const latex = (await textarea.count()) ? await textarea.inputValue() : null;
      cards.push({label, badge, latex});
    }
    results.push({header: header.replace(/\s+/g, ' ').trim(), cards});
  }

  let clipboard = null;
  const copy = page.getByRole('button', {name: '复制'}).first();
  if (await copy.count()) {
    await copy.click();
    await page.waitForTimeout(250);
    clipboard = await page.evaluate(() => navigator.clipboard.readText()).catch(() => null);
  }
  for (const row of await page.locator('.region-result').all()) {
    const insert = row.getByRole('button', {name: '插入到笔记'}).first();
    await insert.click();
    await page.waitForTimeout(250);
  }
  await page.waitForFunction(
    () => (document.querySelector('.markdown-editor')?.value.match(/\$\$/g) ?? []).length >= 6,
    null,
    {timeout: 30000},
  );
  await page.getByRole('button', {name: '保存'}).click();
  await page.waitForFunction(
    () => document.querySelector('.save-state')?.textContent?.includes('已保存'),
    null,
    {timeout: 10000},
  );

  const content = await editor.inputValue();
  const downloadPromise = page.waitForEvent('download', {timeout: 20000}).catch(() => null);
  await page.getByRole('button', {name: '导出 .md'}).click();
  const download = await downloadPromise;
  const downloadPath = download ? await download.path() : null;
  if (download && downloadPath) {
    fs.copyFileSync(downloadPath, 'reports/phase6/multicrop-note.md');
  }
  const texPromise = page.waitForEvent('download', {timeout: 20000}).catch(() => null);
  await page.getByRole('button', {name: '导出 .tex'}).click();
  const texDownload = await texPromise;
  const texPath = texDownload ? await texDownload.path() : null;
  if (texDownload && texPath) {
    fs.copyFileSync(texPath, 'reports/phase6/multicrop-note.tex');
  }

  await page.screenshot({path: output, fullPage: true});

  // Reload and verify the Markdown note (text + three formula blocks) persists.
  await page.reload({waitUntil: 'networkidle'});
  await page.waitForSelector('.note-editor');
  await page.waitForFunction(
    (name) => {
      const title = document.querySelector('.note-title-input');
      if (title?.value === name) return true;
      return [...document.querySelectorAll('.note-row')].some((row) =>
        row.textContent?.includes(name),
      );
    },
    noteName,
    {timeout: 30000},
  );
  if ((await page.locator('.note-title-input').inputValue()) !== noteName) {
    await page.locator('.note-row', {hasText: noteName}).first().click();
    await page.waitForFunction(
      (name) => document.querySelector('.note-title-input')?.value === name,
      noteName,
      {timeout: 10000},
    );
  }
  const reloaded = await page.locator('.markdown-editor').inputValue();
  const persisted = {
    title: (await page.locator('.note-title-input').inputValue()) === noteName,
    text: reloaded.includes('这张图里包含三个独立公式'),
    blocks: (reloaded.match(/\$\$/g) ?? []).length / 2,
  };
  await page.screenshot({path: 'reports/phase6/web-multicrop-reload.png', fullPage: true});

  const payload = {
    output,
    persisted,
    regions: regionCount,
    results,
    clipboard,
    inserted_blocks: (content.match(/\$\$/g) ?? []).length / 2,
    note_chars: content.length,
    downloaded_md: Boolean(download),
    downloaded_tex: Boolean(texDownload),
    consoleErrors,
  };
  fs.writeFileSync('reports/phase6/multicrop-result.json', `${JSON.stringify(payload, null, 2)}\n`);
  console.log(JSON.stringify(payload, null, 2));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
