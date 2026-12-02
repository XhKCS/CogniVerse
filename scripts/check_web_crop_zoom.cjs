#!/usr/bin/env node
/* Verify crop zoom, pan and coordinate invariance in a real browser. */
const fs = require('node:fs');
const {chromium} = require('playwright');

function arg(name, fallback) {
  const index = process.argv.indexOf(`--${name}`);
  return index >= 0 ? process.argv[index + 1] : fallback;
}

async function main() {
  const url = arg('url', 'http://127.0.0.1:8110');
  const image = arg('image', 'reports/phase6/multi-formula-input.png');
  const chrome = arg(
    'chrome',
    `${process.env.HOME}/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome`,
  );
  const output = arg('output', 'reports/phase4/crop-zoom-result.json');
  const screenshot = arg('screenshot', 'reports/phase4/web-crop-zoom.png');
  const browser = await chromium.launch({
    executablePath: chrome,
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const page = await browser.newPage({viewport: {width: 1600, height: 1100}});
  const errors = [];
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text());
  });
  page.on('pageerror', (error) => errors.push(String(error)));

  await page.goto(url, {waitUntil: 'domcontentloaded'});
  await page.waitForSelector('.formula-panel');
  await page.locator('.formula-panel input[type=file]').setInputFiles(image);
  await page.waitForSelector('.crop-stage');
  await page.waitForSelector('.crop-toolbar');

  const viewport = page.locator('.crop-viewport');
  const stage = page.locator('.crop-stage');
  const initial = {
    zoom: await page.locator('.crop-zoom-value').innerText(),
    stage: await stage.boundingBox(),
  };

  await page.getByRole('button', {name: '放大图片'}).click();
  await page.getByRole('button', {name: '放大图片'}).click();
  await page.waitForTimeout(150);
  const zoomed = {
    zoom: await page.locator('.crop-zoom-value').innerText(),
    stage: await stage.boundingBox(),
    view: await viewport.evaluate((element) => ({
      scrollWidth: element.scrollWidth,
      clientWidth: element.clientWidth,
      scrollLeft: element.scrollLeft,
    })),
  };

  await page.getByRole('button', {name: '拖动'}).click();
  const box = await viewport.boundingBox();
  const beforePan = await viewport.evaluate((element) => ({
    left: element.scrollLeft,
    top: element.scrollTop,
  }));
  await page.mouse.move(box.x + box.width * 0.72, box.y + box.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.3, box.y + box.height * 0.4, {steps: 8});
  await page.mouse.up();
  await page.waitForTimeout(150);
  const afterPan = await viewport.evaluate((element) => ({
    left: element.scrollLeft,
    top: element.scrollTop,
  }));

  // Select while zoomed and panned, then compare the DOM rectangle with the
  // expected rectangle computed from the stage's client rect.
  await page.getByRole('button', {name: '框选', exact: true}).click();
  const stageBox = await stage.boundingBox();
  const start = {x: box.x + box.width * 0.25, y: box.y + box.height * 0.3};
  const end = {x: box.x + box.width * 0.62, y: box.y + box.height * 0.7};
  const expected = {
    x: (Math.min(start.x, end.x) - stageBox.x) / stageBox.width,
    y: (Math.min(start.y, end.y) - stageBox.y) / stageBox.height,
    w: Math.abs(end.x - start.x) / stageBox.width,
    h: Math.abs(end.y - start.y) / stageBox.height,
  };
  await page.mouse.move(start.x, start.y);
  await page.mouse.down();
  await page.mouse.move(end.x, end.y, {steps: 8});
  await page.mouse.up();
  await page.waitForTimeout(150);
  const style = await page.locator('.crop-rect').last().evaluate((element) => ({
    left: element.style.left,
    top: element.style.top,
    width: element.style.width,
    height: element.style.height,
  }));
  const number = (value) => Number.parseFloat(value) / 100;
  const actual = {
    x: number(style.left),
    y: number(style.top),
    w: number(style.width),
    h: number(style.height),
  };
  const absoluteError = Object.fromEntries(
    Object.keys(expected).map((key) => [key, Math.abs(expected[key] - actual[key])]),
  );
  await page.screenshot({path: screenshot, fullPage: true});

  await page.getByRole('button', {name: '复位'}).click();
  await page.getByRole('button', {name: '缩小图片'}).click();
  await page.getByRole('button', {name: '缩小图片'}).click();
  await page.waitForTimeout(150);
  const zoomOut = {
    zoom: await page.locator('.crop-zoom-value').innerText(),
    stage: await stage.boundingBox(),
  };

  const payload = {
    initial,
    zoomed,
    beforePan,
    afterPan,
    zoomOut,
    selection: {
      expected,
      actual,
      absoluteError,
      regionCount: await page.locator('.crop-rect').count(),
    },
    consoleErrors: errors,
  };
  fs.mkdirSync(require('node:path').dirname(output), {recursive: true});
  fs.writeFileSync(output, `${JSON.stringify(payload, null, 2)}\n`);
  console.log(JSON.stringify(payload, null, 2));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
