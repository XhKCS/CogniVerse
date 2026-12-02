#!/usr/bin/env node
/* Drive the real UI with Playwright and capture a screenshot. */
const fs = require('node:fs');
const path = require('node:path');

function arg(name, fallback) {
  const index = process.argv.indexOf(`--${name}`);
  return index >= 0 ? process.argv[index + 1] : fallback;
}

const {chromium} = require('playwright');

async function main() {
  const url = arg('url', 'http://127.0.0.1:8110');
  const image = arg('image');
  const output = arg('output', 'reports/phase6/web-workbench.png');
  const chrome = arg(
    'chrome',
    `${process.env.HOME}/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome`,
  );
  if (!image || !fs.existsSync(image)) throw new Error('missing --image');
  fs.mkdirSync(path.dirname(output), {recursive: true});

  const browser = await chromium.launch({
    executablePath: chrome,
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const context = await browser.newContext({viewport: {width: 1500, height: 1100}});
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
  await page.waitForSelector('.app-shell');
  await page.waitForSelector('.note-editor');
  await page.waitForFunction(
    () => document.querySelectorAll('.model-option:not(.disabled)').length > 0,
    null,
    {timeout: 60000},
  );
  await page.locator('.formula-panel input[type=file]').setInputFiles(image);
  await page.waitForSelector('.crop-stage', {timeout: 30000});
  await page.getByRole('button', {name: /识别整图|识别 \d+ 个区域/}).click();
  await page.waitForSelector('.region-result', {timeout: 30000});
  await page.waitForFunction(
    () => {
      const results = [...document.querySelectorAll('.region-result')];
      return results.length > 0 && results.every((row) => row.querySelector('.result-card') && !row.querySelector('.badge.info'));
    },
    null,
    {timeout: 300000},
  );
  let clipboard = null;
  const copy = page.getByRole('button', {name: '复制'}).first();
  if (await copy.count()) {
    await copy.click();
    await page.waitForTimeout(250);
    clipboard = await page.evaluate(() => navigator.clipboard.readText()).catch(() => null);
  }
  const insert = page.getByRole('button', {name: '插入到笔记'}).first();
  if (await insert.count()) {
    await insert.click();
    await page.waitForFunction(
      () => (document.querySelector('.markdown-editor')?.value ?? '').includes('$$'),
      null,
      {timeout: 30000},
    );
    await page.getByRole('button', {name: '保存'}).click();
    await page.waitForFunction(
      () => document.querySelector('.save-state')?.textContent?.includes('已保存'),
      null,
      {timeout: 10000},
    );
  }
  const badges = await page.locator('.result-card .badge').allTextContents();
  await page.screenshot({path: output, fullPage: true});
  console.log(JSON.stringify({output, badges, clipboard, consoleErrors}, null, 2));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
