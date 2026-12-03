const { chromium } = require('playwright');
const assert = require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true});
 const failures=[];
 for(const viewport of [{width:1440,height:900},{width:393,height:852}]){
  const page=await browser.newPage({viewport});
  page.on('pageerror',e=>failures.push(e.message));
  // Verify the self-contained default league without relying on a network request.
  await page.route('**/*',r=>r.request().url().startsWith('http://127.0.0.1:')?r.continue():r.abort());
  await page.goto('http://127.0.0.1:8765/index.html#trade');
  await page.waitForFunction(()=>typeof L!=='undefined'&&L&&L.teams.length===12,{},{timeout:120000});
  await page.waitForSelector('#verdicts .verdict',{timeout:120000});
  const checks=await page.evaluate(()=>{
   const mine=M.me,others=L.teams.filter(t=>t.name!==mine).map(t=>t.name);
   const on=guardInput.checked;
   const a=guardDirection(mine,others[0]),b=guardDirection(others[0],mine),c=guardDirection(others[0],others[1]);
   const z=tradeAdjustment(5,100,105,-1);
   const t=L.teamBy.get(mine),p=L.teamBy.get(others[0]);
   const first=t.roster[0],second=p.roster[0];
   const sent=new Set([first]),received=new Set([second]);
   const x=evalSide(mine,sent,received,others[0]);
   const y=evalSide(others[0],received,sent,mine);
   guardInput.checked=false;
   const off=evalSide(mine,sent,received,others[0]);
   guardInput.checked=on;
   return {on,a,b,c,adjustment:z.amount,finite:[x.c,x.r,y.c,y.r,off.c,off.r].every(Number.isFinite),delta:x.mine-off.mine,guard:x.adjustment,odds:tradeOdds(x,y)};
  });
  assert.equal(checks.on,true);assert.equal(checks.a,-1);assert.equal(checks.b,1);assert.equal(checks.c,0);assert.equal(checks.adjustment,-10.5);assert.ok(checks.finite);assert.ok(Math.abs(checks.delta-checks.guard)<1e-6);assert.ok(!/NaN|Infinity/.test(checks.odds));
  for(const tab of ['team','week','players','trade','league','picks','study','signals','method']){
   await page.evaluate(t=>location.hash=t,tab);
   await page.waitForFunction(t=>!document.getElementById('v-'+t).hidden,tab);
  }
  await page.locator('#tradeGuardrail').uncheck();
  await page.reload();await page.waitForFunction(()=>typeof L!=='undefined'&&L);
  assert.equal(await page.locator('#tradeGuardrail').isChecked(),false);
  await page.close();
  console.log('passed',viewport);
 }
 await browser.close();assert.deepEqual(failures,[]);
})().catch(e=>{console.error(e);process.exit(1)});
