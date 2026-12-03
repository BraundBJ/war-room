const { chromium } = require('playwright');
const assert = require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true});
 const failures=[];
 for(const viewport of [{width:1440,height:900},{width:393,height:852}]){
  const page=await browser.newPage({viewport});
  page.on('pageerror',e=>{failures.push(e.message);console.error('PAGE ERROR',e.stack)}); page.on('console',m=>{if(m.type()==='error')console.error('BROWSER',m.text())});
  // Verify the self-contained default league without relying on a network request.
  await page.route('**/*',r=>r.request().url().startsWith('http://127.0.0.1:')?r.continue():r.abort());
  const response=await page.goto('http://127.0.0.1:8765/index.html#trade'); assert.equal(response.status(),200); console.log('page title',await page.title());
  await page.waitForFunction(()=>document.querySelectorAll('#tA option').length===12);
  await page.waitForSelector('#verdicts .verdict',{timeout:120000});
  assert.equal(await page.locator('#tradeGuardrail').isChecked(),true);
  const before=await page.locator('#verdicts').innerText();
  assert.match(before,/Personal trade guardrail/);
  assert.ok(!/NaN|Infinity/.test(before));
  await page.locator('#tradeOddsBtn').click();
  assert.ok(!/NaN|Infinity/.test(await page.locator('#tradeOddsOut').innerText()));
  await page.evaluate(()=>location.hash='method'); await page.locator('#tradeGuardrail').uncheck(); await page.evaluate(()=>location.hash='trade'); await page.locator('#verdicts').waitFor({state:'visible'});
  const after=await page.locator('#verdicts').innerText();
  assert.doesNotMatch(after,/Personal trade guardrail/);
  assert.notEqual(before,after);
  await page.evaluate(()=>location.hash='method'); await page.locator('#tradeGuardrail').check(); await page.evaluate(()=>location.hash='trade'); await page.locator('#verdicts').waitFor({state:'visible'});
  const teams=await page.locator('#tA option').evaluateAll(os=>os.map(o=>o.value).filter(v=>v!=='BraundJB'));
  await page.locator('#tA').selectOption(teams[0]);await page.locator('#tB').selectOption(teams[1]);
  await page.locator('#lA input').first().check();await page.locator('#lB input').first().check();
  assert.doesNotMatch(await page.locator('#verdicts').innerText(),/Personal trade guardrail/);
  for(const tab of ['team','week','players','trade','league','picks','study','signals','method']){
   await page.evaluate(t=>location.hash=t,tab);
   await page.waitForFunction(t=>!document.getElementById('v-'+t).hidden,tab);
  }
  await page.evaluate(()=>location.hash='study');
  await page.locator('#studyEdition').waitFor({state:'visible'});
  assert.match(await page.locator('#v-study').innerText(),/23,461/);
  assert.match(await page.locator('#v-study').innerText(),/Position breakdown/);
  await page.locator('#studyRoundV2 button[data-v="1"]').click();
  await page.locator('#studyPosV2 button[data-v="WR"]').click();
  assert.match(await page.locator('#v-study').innerText(),/R1 WR/);
  await page.locator('#studyEdition button[data-v="original"]').click();
  assert.match(await page.locator('#v-study').innerText(),/Original rookie draft study/);
  await page.locator('#studyEdition button[data-v="revised"]').click();
  assert.match(await page.locator('#v-study').innerText(),/Chronological prediction tests/);
  assert.doesNotMatch(await page.locator('#v-study').innerText(),/NaN|Infinity/);
  await page.evaluate(()=>location.hash='trade');await page.waitForFunction(()=>!document.getElementById('v-trade').hidden);
  await page.evaluate(()=>location.hash='method'); await page.locator('#tradeGuardrail').uncheck(); await page.evaluate(()=>location.hash='trade'); await page.locator('#verdicts').waitFor({state:'visible'});
  await page.reload();await page.waitForFunction(()=>document.querySelectorAll('#tA option').length===12);
  assert.equal(await page.locator('#tradeGuardrail').isChecked(),false);
  await page.close();
  console.log('passed',viewport);
 }
 await browser.close();assert.deepEqual(failures,[]);
})().catch(e=>{console.error(e);process.exit(1)});
