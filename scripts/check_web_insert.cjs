#!/usr/bin/env node
/* Verify the note editor's Insert -> Formula menu. */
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
  const page = await browser.newPage({viewport: {width: 1500, height: 1000}});
  const consoleErrors = [];
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text());
  });
  page.on('pageerror', (error) => consoleErrors.push(String(error)));
  await page.goto(url, {waitUntil: 'networkidle'});
  await page.waitForSelector('.note-editor');
  const noteName = `插入菜单测试 ${Date.now()}`;
  await page.locator('.note-create input').fill(noteName);
  await page.getByRole('button', {name: '新建'}).click();
  await page.waitForFunction(
    (name) => document.querySelector('.note-title-input')?.value === name,
    noteName,
    {timeout: 10000},
  );
  await page.getByRole('button', {name: '插入 ▾'}).click();
  await page.waitForSelector('.insert-menu');
  const menuText = await page.locator('.insert-menu').innerText();
  const hasBlock = menuText.includes('插入公式块');
  const hasUpload = menuText.includes('上传图片识别公式');
  await page.getByRole('menuitem', {name: /插入公式块/}).click();
  await page.waitForFunction(
    () => (document.querySelector('.markdown-editor')?.value ?? '').includes('$$'),
    null,
    {timeout: 10000},
  );
  const value = await page.locator('.markdown-editor').inputValue();
  await page.getByRole('button', {name: '保存'}).click();
  await page.waitForFunction(
    () => document.querySelector('.save-state')?.textContent?.includes('已保存'),
    null,
    {timeout: 10000},
  );
  const payload = {
    menu_has_block: hasBlock,
    menu_has_upload: hasUpload,
    inserted: value.includes('$$\n\n$$'),
    consoleErrors,
  };
  fs.writeFileSync(
    'reports/phase6/insert-menu-result.json',
    `${JSON.stringify(payload, null, 2)}\n`,
  );
  console.log(JSON.stringify(payload, null, 2));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
