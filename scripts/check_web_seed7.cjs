const fs=require('node:fs'); const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch({executablePath:`${process.env.HOME}/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome`,headless:true,args:['--no-sandbox']});const p=await b.newPage({viewport:{width:1600,height:1100}});const errs=[];p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});p.on('pageerror',e=>errs.push(String(e)));await p.goto('http://127.0.0.1:8110',{waitUntil:'domcontentloaded'});await p.waitForSelector('.formula-panel');await p.waitForFunction(()=>document.querySelectorAll('.model-option').length===4,null,{timeout:30000});
 const options=p.locator('.model-option');
 for(let i=0;i<await options.count();i++){const opt=options.nth(i);const text=await opt.innerText();const input=opt.locator('input[type=checkbox]');if(text.includes('seed7')){if(!(await input.isChecked())) await input.check();}else if(await input.isChecked()) await input.uncheck();}
 await p.locator('.formula-panel input[type=file]').setInputFiles('reports/phase4/bttr_seed7_samples/001.jpg');
 await p.waitForSelector('.crop-stage');
 await p.getByRole('button',{name:/识别整图|识别 \d+ 个区域/}).click();
 await p.waitForSelector('.result-card',{timeout:30000});
 await p.waitForFunction(()=>{const c=document.querySelector('.result-card textarea');return c && c.value.length>0;},null,{timeout:60000});
 const latex=await p.locator('.result-card textarea').first().inputValue();
 console.log('seed7 latex:',JSON.stringify(latex)); console.log('errors',errs);
 await p.screenshot({path:'reports/phase4/web-seed7-001.png',fullPage:true});
 fs.writeFileSync('reports/phase4/web-seed7-001.json',JSON.stringify({latex,errors:errs},null,2));
 await b.close();})().catch(e=>{console.error(e);process.exit(1)});
