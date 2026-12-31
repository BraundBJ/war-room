// Read-only view over NFL evidence, joined to whichever league is open.
const renderExpanded = (() => {
  const root = document.getElementById('v-succession-expanded');
  const feed = JSON.parse(document.getElementById('succession-data').textContent);
  const extra = JSON.parse(document.getElementById('expanded-data').textContent);
  const paths = ['Direct succession','Organic breakout','Injury cover','Future vacancy'];
  const options = xs => xs.map(x=>`<option>${esc(x)}</option>`).join('');
  const teams = [...new Set(feed.players.map(r=>r.team))].sort();
  const reports = extra.report || [];
  const get = k=>root.querySelector('#sx-'+k);
  const profiles = {
    // Target PPG, normal usage at starter level, lead-age threshold, weighting.
    QB:[16, .85, 34, [27,18,27,16,9,3]],
    RB:[12, .48, 28, [24,24,24,12,10,6]],
    WR:[12, .21, 30, [15,32,20,16,10,7]],
    TE:[9, .17, 30, [18,27,23,15,11,6]]
  };
  const weights = ['Vacancy','Production','Role access','Draft capital','Work available','Usage change'];
  const clamp = x=>Math.max(0,Math.min(100,Math.round(x)));
  const player = id=>P[byId.get(id)];
  const games = p=>(p?.w26||[]).filter(w=>!w[4] && w[2]!=null);
  const metric = (p,w)=>w[p==='QB'?2:3];
  const avg = a=>a.length?a.reduce((s,x)=>s+x,0)/a.length:null;
  // Over the Cap exports franchise nicknames, Sleeper uses abbreviations.
  const nicknames = {
    ARI:'Cardinals',ATL:'Falcons',BAL:'Ravens',BUF:'Bills',CAR:'Panthers',CHI:'Bears',
    CIN:'Bengals',CLE:'Browns',DAL:'Cowboys',DEN:'Broncos',DET:'Lions',GB:'Packers',
    HOU:'Texans',IND:'Colts',JAX:'Jaguars',KC:'Chiefs',LAC:'Chargers',LAR:'Rams',
    LV:'Raiders',MIA:'Dolphins',MIN:'Vikings',NE:'Patriots',NO:'Saints',NYG:'Giants',
    NYJ:'Jets',PHI:'Eagles',PIT:'Steelers',SEA:'Seahawks',SF:'49ers',TB:'Buccaneers',
    TEN:'Titans',WAS:'Commanders'
  };
  const salary = (r,y)=> {
    if (!r) return false;
    const team = extra.pay?.[r.id]?.[y];
    return !!team && [r.team,nicknames[r.team],({LAR:'LA',JAX:'JAC',WAS:'WSH'})[r.team]].includes(team);
  };
  const rooms = new Map();
  for (const r of feed.players) {
    const k=r.team+r.pos;
    if (!rooms.has(k)) rooms.set(k,[]);
    rooms.get(k).push(r);
  }
  function assess(r) {
    const p=player(r.id), pos=r.pos, room=rooms.get(r.team+pos);
    const [bar,full,aging,w]=profiles[pos];
    const ahead=room.filter(x=>x.depth && r.depth && x.depth<r.depth);
    const injured=ahead.find(x=>x.out && r.opening?.some(a=>a.startsWith(x.name+' (')));
    const lead=injured || room.find(x=>x.name===r.lead) || ahead[0];
    const incumbent=player(lead?.id);
    const name=lead?.name || r.lead;
    const history=games(p), recent=history.slice(-3);
    // Count games in which both players actually logged offense, not practice reports.
    const shared=new Set(games(incumbent).filter(x=>x[2]>0).map(x=>x[0]));
    const together=history.filter(x=>shared.has(x[0]) && x[2]>0 && metric(pos,x)!=null);
    const withLead=avg(together.map(x=>metric(pos,x)));
    const usage=avg(recent.map(x=>metric(pos,x)).filter(x=>x!=null));
    const typical=avg(history.map(x=>metric(pos,x)).filter(x=>x!=null));
    const leadUsage=avg(games(incumbent).map(x=>metric(pos,x)).filter(x=>x!=null));
    const delta=usage!=null && typical!=null && history.length>=5 ? usage-typical : null;
    const info=extra.details?.[r.id] || {}, odds=extra.pred?.[r.id] || {};
    const cover=!!injured || !!r.opening || (r.reason==='Injury cover' && !r.departed);
    const paid=salary(lead,2027), short=salary(lead,2026) && !paid;
    const watch=!r.departed && !paid && (r.reason==='Contract' || short);
    const old=incumbent?.age>=aging;
    const growing=!!r.was || r.signals.some(s=>s.endsWith(' up')) || (delta!=null && delta>=full*.2);
    const path=cover?2:r.departed?0:r.reason==='Usage'?1:watch||old?3:!name||growing?1:0;
    const volume=withLead!=null && together.length>=3 ? withLead : typical;
    const vacancy=r.departed?98:watch?73:paid?(old?42:24):old?60:name?38:45;
    const production=p?.ppg!=null?clamp(72*p.ppg/bar+24*(volume??0)/full):null;
    const access=r.depth?clamp(94-20*Math.max(0,r.depth-(pos==='WR'?3:1))-6*ahead.filter(x=>!x.out).length):null;
    const capital=info.pick?clamp(107-22*Math.log2(1+info.pick/14)):null;
    const factors=[vacancy,production,access,capital,leadUsage==null?null:clamp(100*leadUsage/full),delta==null?null:clamp(50+delta*110/full)];
    // Missing evidence shrinks toward a conservative prior. Further penalize small samples and cover.
    const sample=Math.min(1,history.length/8);
    const score=clamp(factors.reduce((s,x,i)=>s+(x??30)*w[i]/100,0) - (1-sample)*14 - (r.out?13:0) - (cover?12:0));
    const conf=history.length>=8 && r.depth && !r.out && (!name||together.length>=4)?'High':
      history.length>=4 && r.depth?'Medium':'Low';
    const candidate=!!(r.note||r.was||r.opening||r.departed||((r.depth||99)<=(pos==='WR'?6:4) &&
      (p?.ppg??0)<bar && (ahead.length||growing||p?.age<=(pos==='QB'?26:24))));
    return {r,p,room,lead,name,path,history,usage,withLead,together,cover,watch,paid,short,old,growing,
      factors,score,conf,candidate,info,odds,w,bar};
  }
  const pool=feed.players.map(assess);
  let limit=24, mode='rank';
  const modes={rank:'Top candidates',value:'Value targets',moves:'Emerging',contract:'Contract watch',all:'All players'};
  root.innerHTML=`
    <div class="sx-head"><div><h2>Succession Expanded <small>Experimental</small></h2>
    <div class="sx-muted">Depth · ${esc(feed.at.slice(0,10))} &nbsp; / &nbsp; Usage · 2026 W${feed.week}</div></div>
    <span id="sx-league"></span></div>
    <div class="panel sx-tools"><div id="sx-modes"></div>
    <div class="sx-filter">
      <input id="sx-search" type="search" aria-label="Search player, incumbent or owner" placeholder="Player, incumbent or owner">
      <select id="sx-pos" aria-label="Position"><option value="">Position</option>${options(POS4)}</select>
      <select id="sx-team" aria-label="NFL team"><option value="">NFL team</option>${options(teams)}</select>
      <select id="sx-own" aria-label="Ownership"><option value="">All rosters</option><option value="free">Waivers</option><option value="mine">My roster</option><option value="other">Rivals</option></select>
      <select id="sx-path" aria-label="Path"><option value="">All paths</option>${options(paths)}</select>
      <select id="sx-sort" aria-label="Rank by"><option value="score">6 mo · Role score</option><option value="1">2027 · Breakout</option><option value="2">2028 · Breakout</option><option value="buy">Acquisition</option></select>
      <button type="button" id="sx-reset">Reset</button>
    </div></div>
    <div class="sx-muted">2027 and 2028 show the chance of a breakout season. “Met” means the player already averages enough points.</div>
    <div class="sx-head"><strong id="sx-count" aria-live="polite"></strong>
    <span class="sx-muted">Role and acquisition scores out of 100</span></div>
    <div id="sx-list"></div><button type="button" id="sx-more">Show more players</button>
    <details class="panel sx-method"><summary>Scoring and historical results</summary>
    <p>6 months · The role score weighs a possible vacancy, scoring and usage, depth rank, draft capital, available workload and recent usage. Missing inputs receive 30/100. Short samples, absences and temporary cover lower the score. Confidence grades describe evidence coverage. Game snaps cannot confirm practice reps.</p>
    <p>Acquisition · The role score is discounted by up to 45% for expensive players, using the percentile of their FantasyCalc price within position. Unpriced players stay unranked for acquisition. Value targets exclude your roster. Salary coverage comes from nflverse / Over the Cap. A missing future salary can reflect incomplete data, options or a contract decision.</p>
    <p>12 and 24 months · Separate position models estimate a season of 8+ games averaging at least 16 PPR points at QB, 12 at RB or WR, or 9 at TE. Eligible players have at least three games below the scoring threshold on average through model week ${extra.week??M.modelWeek}. Each model uses prior seasons, age, draft position, snaps, production, efficiency and workload. Met means the current scoring average already clears the threshold. A dash means insufficient data.</p>
    <p>Each test trains only on outcomes completed before that season. Hits compare the top ten per position per year with a model using only recent usage change. Misses include players who disappeared. Lower Brier scores mean smaller probability errors. These tests cover the breakout estimates only. The role and acquisition scores are experimental.</p>
    ${reports.length ? reports.map(x=>`<div class="sx-record"><b>${esc(x.pos)} · +${x.h} yr</b><span>${x.start}–${x.end} · ${x.n} cases · ${pct(x.rate)} hit overall</span><span>${x.hits}/${x.picked} hits · ${x.picked-x.hits} misses · usage alone ${x.baseline}/${x.picked} · Brier ${x.brier}</span></div>`).join(''):'<p>Historical fits unavailable in this build.</p>'}
    <p>Market follow-up · Top 20 priced breakout forecasts from the first available build each month. Six and twelve months use the next-season model. Twenty-four uses the second season. Returns use raw 1QB FantasyCalc prices.</p>
    <div id="sx-market"></div>
    </details>`;
  function card(x,rank,opened) {
    const {r,p,lead,name,path,history,usage,withLead,together,cover,watch,paid,short,old,info,odds,conf,score,buy,factors,w,market,room}=x;
    const unit=r.pos==='RB'?'carry share':r.pos==='QB'?'snap share':'target share';
    const obstacle=name||'the current starters';
    const catalyst=r.departed?`${name} left the room.`:cover?`Watch the split when ${obstacle} returns.`:
      watch?`Track ${obstacle} through free agency.`:old?`${name} is ${player(lead.id).age}. Watch for a smaller role.`:
      r.was?`Depth rank improved from ${r.was} to ${r.depth}.`:name?`More ${unit} alongside ${name} would strengthen the case.`:`Watch for sustained growth in ${unit}.`;
    const payYears=[2026,2027,2028].filter(y=>salary(lead,y));
    const hitInfo=p?.ppg>=x.bar ? 'Already at the '+x.bar+' PPR/G threshold' : 'No qualifying forecast';
    const risk=r.out?`${r.name} is listed ${r.status||'unavailable'}.`:cover?'Temporary work can disappear when the starter returns.':
      paid?`${name} could retain the role in 2027.`:history.length<4?'Fewer than four usable games.':room.length>3?`${room.length-1} other ${r.pos}s are listed in ${r.team}.`:'A draft pick or outside signing could take the opening.';
    const detail=info.eff!=null?`${r.pos==='RB'?'Yards/carry':r.pos==='QB'?'Yards/attempt':'Yards/target'} ${info.eff}`:'';
    const price=market==null?'No FC price':'FC '+f0(market);
    const yearCell=h=>odds[h]!=null?pct(odds[h]):p?.ppg>=x.bar?'Met':'—';
    return `<details data-sx="${esc(r.id)}" ${opened?'open':''}>
     <summary><span class="sx-num">${rank}</span>
      <span class="sx-id"><b>${esc(r.name)}</b><small>${esc(r.team)} · ${esc(r.pos)}${r.depth||'–'} · ${esc(x.owner)}</small></span>
      <span class="sx-type">${paths[path]}<small>${esc(name||'No named incumbent')}</small></span>
      <span class="sx-score"><b>${score}</b><small>6 mo · Role</small></span>
      <span><b>${yearCell(1)}</b><small>2027</small></span>
      <span><b>${yearCell(2)}</b><small>2028</small></span>
      <span><b>${buy??'—'}</b><small>Acquire</small></span><span class="sx-arrow">⌄</span>
     </summary>
     <div class="sx-body">
       <div><strong>${conf} confidence · ${price}</strong>
       ${odds[1]==null && odds[2]==null?`<p class="sx-muted">${hitInfo} · No new breakout estimate</p>`:''}
       ${name?`<p><b>${esc(name)}</b> · ${r.departed?'No longer on this team':payYears.length?'Base salary listed for '+payYears.join(', '):'No matching salary record'}</p>`:''}
       <p><b>Catalyst</b> · ${esc(catalyst)}</p><p><b>Risk</b> · ${esc(risk)}</p>
       ${r.note&&!r.departed?`<p class="sx-muted">Dec 2026 scouting note · ${esc(r.note)}</p>`:''}
       <p>Recent ${unit} · ${pct(usage)} over ${Math.min(3,history.length)} games${name?`<br>With ${esc(name)} on offense · ${pct(withLead)} in ${together.length} shared games`:''}</p>
       <p>${[p?.ppg!=null?f1(p.ppg)+' PPR/G':'',detail,info.pick?'Draft pick '+info.pick:''].filter(Boolean).join(' · ')}</p>
       ${p?`<button type="button" class="pname" data-pid="${esc(r.id)}">View ${esc(r.name)}</button>`:''}</div>
       <div>${weights.map((label,i)=>`<div class="sx-factor"><span>${label} · ${w[i]}%</span><span><i style="width:${factors[i]??0}%"></i></span><b>${factors[i]??'—'}</b></div>`).join('')}
       <p class="sx-muted">${esc(r.team)} ${esc(r.pos)} depth · ${room.map(a=>esc((a.depth||'–')+' '+a.name+(a.status?' ('+a.status+')':''))).join(' · ')}</p></div>
     </div></details>`;
  }
  function draw() {
    if (!L) return;
    get('market').textContent=(HIST?.expandedMarket||[]).map(x=>
      x.months+' mo · '+(x.n?Math.round(100*x.median)+'% median across '+x.n+' observations':'Pending')+
      (x.missing?' ('+x.missing+' missing)':'')).join(' / ') || 'Awaiting market history.';
    const owners=new Map();
    L.teams.forEach(t=>[...(t.rawRoster||t.roster),...(t.reserve||[]),...(t.rawTaxi||[])].forEach(id=>owners.set(String(id),t)));
    get('league').textContent=L.name+' · '+(L.live?'Live rosters':'Saved rosters');
    const q=get('search').value.trim().toLowerCase(), sort=get('sort').value;
    const prices=L.market || {};
    const values=Object.fromEntries(POS4.map(pos=>[pos,pool.filter(a=>a.r.pos===pos).map(a=>prices[a.r.id]).filter(Number.isFinite)]));
    const rows=pool.map(a=>{
      const {r}=a, t=owners.get(r.id), owner=t?.label||'Free agent', group=!t?'free':t.name===ME?'mine':'other';
      const market=prices[r.id], list=values[r.pos];
      const buy=Number.isFinite(market)&&list.length>1 ? clamp(a.score*(1-.45*list.filter(v=>v<market).length/(list.length-1))) : null;
      return {...a,owner,group,market,buy};
    }).filter(x=>(!q||[x.r.name,x.name,x.owner,x.r.team].join(' ').toLowerCase().includes(q)) &&
      (!get('pos').value||get('pos').value===x.r.pos) && (!get('team').value||get('team').value===x.r.team) &&
      (!get('own').value||get('own').value===x.group) && (!get('path').value||get('path').value===paths[x.path]));
    const ok=(x,m)=>({rank:x.candidate,value:x.candidate&&x.buy!=null&&x.group!=='mine',moves:x.growing||x.r.departed,
      contract:x.watch,all:true})[m];
    get('modes').innerHTML=Object.entries(modes).map(([key,label])=>`<button type="button" data-mode="${key}" aria-pressed="${mode===key}">${label} <b>${rows.filter(x=>ok(x,key)).length}</b></button>`).join('');
    const val=x=>sort==='score'?x.score:sort==='buy'?x.buy:x.odds[sort];
    const list=rows.filter(x=>ok(x,mode) && (sort==='score'||val(x)!=null)).sort((a,b)=>val(b)-val(a)||b.score-a.score||a.r.name.localeCompare(b.r.name));
    const opened=new Set([...get('list').querySelectorAll('details[open]')].map(x=>x.dataset.sx));
    get('count').textContent=list.length+' players · '+get('sort').selectedOptions[0].textContent;
    get('list').innerHTML=list.slice(0,limit).map((x,i)=>card(x,i+1,opened.has(x.r.id))).join('') ||
      '<p class="lede keep">No eligible players with these filters and data. Reset or try All players.</p>';
    get('more').hidden=limit>=list.length;
  }
  root.addEventListener('click', e=>{
    const b=e.target.closest('button');
    if (!b) return;
    if (b.dataset.mode) {mode=b.dataset.mode;limit=24;get('sort').value=mode==='value'?'buy':'score';}
    else if (b===get('more')) limit+=36;
    else if (b===get('reset')) {
      mode='rank';limit=24;get('search').value='';
      root.querySelectorAll('select').forEach(s=>s.selectedIndex=0);
    } else return;
    draw();
  });
  root.querySelectorAll('select,input').forEach(el=>el.addEventListener('input',()=>{
    if (el===get('search') && el.value && mode==='rank') mode='all';
    limit=24;draw();
  }));
  return draw;
})();
