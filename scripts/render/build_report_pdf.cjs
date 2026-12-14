#!/usr/bin/env node
/* Render a standalone report HTML to A4 PDF with page numbers. */
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const {chromium}=require('playwright');

(async()=>{
  const input=process.argv[2], output=process.argv[3];
  if(!input || !output){
    console.error('usage: build_report_pdf.cjs <report.html> <report.pdf>');
    process.exit(2);
  }
  const executablePath=process.env.CHROME_PATH ||
    `${process.env.HOME}/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome`;
  const browser=await chromium.launch({executablePath,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
  const page=await browser.newPage();
  await page.goto(pathToFileURL(path.resolve(input)).href,{waitUntil:'load'});
  await page.emulateMedia({media:'print'});
  await page.evaluate(async()=>{
    await document.fonts.ready;
    await Promise.all([...document.images].map(img=>img.complete?Promise.resolve():new Promise(resolve=>{
      img.addEventListener('load',resolve,{once:true});
      img.addEventListener('error',resolve,{once:true});
    })));
  });
  await page.pdf({
    path:output,format:'A4',printBackground:true,displayHeaderFooter:true,
    margin:{top:'20mm',bottom:'18mm',left:'22mm',right:'20mm'},
    headerTemplate:'<div></div>',
    footerTemplate:`<div style="width:100%;padding:0 22mm;font-size:8px;color:#666;display:flex;justify-content:space-between;">
      <span>CogniVerse · 手写数学公式识别与 LaTeX 转写</span>
      <span>第 <span class="pageNumber"></span> 页 / 共 <span class="totalPages"></span> 页</span>
    </div>`,
  });
  await browser.close();
  console.log(JSON.stringify({input:path.resolve(input),output:path.resolve(output)}));
})().catch(err=>{console.error(err);process.exit(1);});
