const { chromium } = require('playwright');
const assert = require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true});
 const failures=[];
 const live=process.env.WAR_ROOM_LIVE_URL;
 const base=process.env.WAR_ROOM_TEST_URL||live||'http://127.0.0.1:8765/index.html';
 for(const viewport of [{width:1440,height:900},{width:393,height:852}]){
  const page=await browser.newPage({viewport});
  page.on('pageerror',e=>{failures.push(e.message);console.error('PAGE ERROR',e.stack)}); page.on('console',m=>{if(m.type()==='error')console.error('BROWSER',m.text())});
  const net=[];
  page.on('requestfailed',r=>{const u=new URL(r.url());net.push({host:u.hostname,resource:r.resourceType(),status:r.failure()?.errorText});});
  page.on('response',r=>{const u=new URL(r.url());if(r.status()>=400||/history\.json$|track\.json$/.test(u.pathname))net.push({host:u.hostname,resource:u.hostname==='braundbj.github.io'?u.pathname.split('/').at(-1):r.request().resourceType(),status:r.status()});});
  if(!live && !process.env.WAR_ROOM_TEST_URL) await page.route('**/*',r=>r.request().url().startsWith('http://127.0.0.1:')?r.continue():r.abort());
  const response=await page.goto(base+'#trade'); assert.equal(response.status(),200); console.log('page title',await page.title());
  await page.waitForFunction(()=>document.querySelectorAll('#tA option').length===12);
  await page.waitForLoadState('networkidle',{timeout:30000}).catch(()=>{});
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
  for(const side of ['#lA','#lB']) while(await page.locator(side+' input:checked').count()) await page.locator(side+' input:checked').first().uncheck();
  for(const team of teams.filter(t=>t!==teams[1])) { if(await page.locator('#lA input[value^="pk-"]').count()) break; await page.locator('#tA').selectOption(team); }
  const pk=page.locator('#lA input[value^="pk-"]').first(); await pk.check();
  const pickOnly=await page.locator('#verdicts').innerText(); assert.match(pickOnly,/Future draft capital gained \/ lost/); assert.equal(await page.locator('[aria-label="Contender scale 0 on a scale of minus 100 to 100"]').count(),2); assert.ok(!/NaN|Infinity/.test(pickOnly));
  await pk.uncheck();
  for(const tab of ['team','week','players','trade','league','picks','study','signals','method']){
   await page.evaluate(t=>location.hash=t,tab);
   await page.waitForFunction(t=>!document.getElementById('v-'+t).hidden,tab);
   if(tab==='picks'){const rows=page.locator('table[data-key="allpicks"] tbody tr'); assert.ok(await rows.count()>0); const vals=await rows.evaluateAll(rs=>rs.map(r=>[r.cells[4].textContent,r.cells[5].textContent])); assert.ok(vals.every(([c,r])=>Number(c.replaceAll(',',''))===0 && Number.isFinite(Number(r.replaceAll(',',''))) && Number(r.replaceAll(',',''))>=0)); assert.ok(vals.some(([,r])=>Number(r.replaceAll(',',''))>0)); }
  }
  await page.evaluate(()=>location.hash='trade');await page.waitForFunction(()=>!document.getElementById('v-trade').hidden);
  await page.evaluate(()=>location.hash='method'); await page.locator('#tradeGuardrail').uncheck(); await page.evaluate(()=>location.hash='trade'); await page.locator('#verdicts').waitFor({state:'visible'});
  await page.reload();await page.waitForFunction(()=>document.querySelectorAll('#tA option').length===12);
  assert.equal(await page.locator('#tradeGuardrail').isChecked(),false);
  if(live){
   await page.waitForLoadState('networkidle',{timeout:15000}).catch(()=>{});
   for(const asset of ['history.json','track.json']){const r=await page.request.get(new URL(asset,base).href); assert.equal(r.status(),200,asset+' must be present in production'); const j=await r.json(); assert.ok(j&&typeof j==='object',asset+' must be JSON');}
   console.log('Live network diagnostics',JSON.stringify(net));
   assert.ok(!net.some(x=>x.host==='braundbj.github.io' && typeof x.status==='number' && x.status>=400),'Production first-party resource error');
  }
  await page.close();
  console.log('passed',viewport);
 }
 await browser.close();assert.deepEqual(failures,[]);
})().catch(e=>{console.error(e);process.exit(1)});
