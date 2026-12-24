
const renderSuccession = (() => {
  const feed = JSON.parse(document.getElementById('succession-data').textContent);
  const root = document.getElementById('v-succession');
  const teams = [...new Set(feed.players.map(r => r.team))].sort();
  const labels = {focus:'Watch & moves', moves:'Moving up', ideas:'Succession paths', pinned:'Saved', all:'All players'};
  let mode = 'focus', limit = 24;
  let saved = new Set();
  try { saved = new Set(JSON.parse(store.get('wr-succession') || '[]')); } catch {}
  const opts = list => list.map(v => `<option>${esc(v)}</option>`).join('');
  const updated = new Date(feed.at).toLocaleString('en-US', {month:'short', day:'numeric', hour:'numeric', minute:'2-digit', timeZoneName:'short'});
  root.innerHTML = `
    <div class="sc-head"><div><h2>Succession tracker</h2>
    <div class="sc-info">${teams.length} NFL teams · Depth as of ${esc(updated)} · Usage through ${feed.season} W${feed.week}</div></div>
    <div class="sc-info" id="sc-league"></div></div>
    <div class="panel">
      <div class="sc-modes" id="sc-modes"></div>
      <div class="sc-filter">
        <input id="sc-q" type="search" aria-label="Find a player, incumbent or fantasy owner" placeholder="Player, incumbent or fantasy owner">
        <select id="sc-team" aria-label="NFL team"><option value="">NFL team</option>${opts(teams)}</select>
        <select id="sc-pos" aria-label="Position"><option value="">Position</option>${opts(POS4)}</select>
        <select id="sc-own" aria-label="Ownership"><option value="">Owner</option><option value="free">Free agents</option><option value="mine">My roster</option><option value="other">Rivals</option></select>
        <button type="button" class="sc-btn" id="sc-clear">Reset</button>
      </div>
      <details><summary>How to read the signals</summary>
      <p class="sc-explain">Each succession path is a scouting idea from December 2026. The player listed ahead may share work with several backups. Verify role and contract changes before trading. Open a position group to see the competition.</p>
      <p class="sc-explain">Sleeper ranks and injuries refresh on site builds. A promotion is a better listed rank near the top of the depth chart. Injury cover means a player ahead is unavailable, with no guarantee of touches. Rank gains and departures stay visible for seven days. ${feed.baseline?'The comparison uses the previous published board.':'This build sets a new depth baseline.'}</p>
      <p class="sc-explain">Usage compares the previous three appearances with the latest two. Both recent games must improve. Snap share must rise by at least 15 percentage points on average, carry or target share by 7. Small or stale samples are omitted. ${feed.weekly?'':'Weekly signals are paused for the offseason.'} FC is the FantasyCalc 1QB market snapshot. Saving a player bookmarks them on this device only.</p></details>
    </div>
    <div class="sc-head"><b id="sc-count" aria-live="polite"></b><span class="sc-info">Usage averages · prior 3 → latest 2 games</span></div>
    <div id="sc-results"></div>
    <button type="button" class="sc-btn" id="sc-more">Show more players</button>`;
  const el = id => root.querySelector('#sc-'+id);
  let owners = new Map();
  const owned = r => owners.get(r.id);
  const manager = r => owned(r)?.label || 'Free agent';
  const group = r => !owned(r) ? 'free' : owned(r).name === ME ? 'mine' : 'other';
  const signal = r => !!r.signals.length;
  const eligible = (r, m) => ({focus:signal(r)||r.note, moves:signal(r), ideas:r.note, pinned:saved.has(r.id), all:true})[m];
  const score = r => 6*Number(!!r.opening) + 6*Number(!!r.was) + 3*r.signals.length + 2*Number(!!r.note) + Number(group(r)!=='other') - Number(r.out);
  const stat = (name, v) => v ? `<span>${esc(name)}<b>${v[0]}% → ${v[1]}%</b></span>` : '';
  function card(r, open) {
    const pinned = saved.has(r.id);
    const room = feed.players.filter(a=>a.team===r.team && a.pos===r.pos);
    const market = D.market?.[r.id];
    const change = [];
    if (r.opening) change.push('Ahead and unavailable · '+r.opening.join(', '));
    if (r.was) change.push(`Depth rank ${r.was} → ${r.depth} on ${r.since}`);
    if (r.lead && !r.opening) change.push((r.departed?'No longer listed here · ':'Role to watch · ')+r.lead);
    const next = r.out ? 'Wait for a return to action.' : r.opening ? 'Check active players and the likely split before kickoff.' :
      r.was ? 'Look for first-team work to confirm the change.' : 'Check the next healthy lineup for repeat usage.';
    return `<article class="panel sc-card ${signal(r)?'sc-active':''}" data-sc="${esc(r.id)}">
      <div class="sc-person"><div>
        <div class="sc-sub">${esc(r.team)} · ${esc(r.pos)}${r.depth||''} · ${esc(manager(r))}${group(r)==='mine'?' · Yours':''}</div>
        ${byId.has(r.id)?`<button type="button" class="sc-name pname" data-pid="${esc(r.id)}">${esc(r.name)}</button>`:`<span class="sc-name">${esc(r.name)}</span>`}
      </div><button type="button" aria-label="Save ${esc(r.name)}" class="sc-btn" data-save="${esc(r.id)}" aria-pressed="${pinned}">${pinned?'★ Saved':'☆ Save'}</button></div>
      <div class="sc-badges">
        ${r.signals.map(v=>`<span class="gain">${esc(v)}</span>`).join('')}
        ${r.status?`<span class="${r.out?'absent':''}">${esc(r.status)}</span>`:''}
        ${r.reason && !r.signals.includes(r.reason)?`<span>${esc(r.reason)} watch</span>`:''}
      </div>
      ${change.length?`<strong>${change.map(esc).join('<br>')}</strong>`:''}
      ${r.note || signal(r) || r.out ? `<div>${esc(r.departed?'Check incoming competition before assuming this role transfers.':r.note || next)}</div>`:''}
      <div class="sc-stats sc-sub">${stat('Snap share',r.snap)}${r.pos==='QB'?'':stat(r.pos==='RB'?'Carry share':'Target share',r.share)}
      ${market!=null?`<span>FC value<b>${f0(market)}</b></span>`:''}</div>
      <details ${open?'open':''}><summary>${esc(r.team)} ${esc(r.pos)} depth chart · ${room.length} players</summary>
      ${room.map(a=>`<div class="sc-peer"><span>${a.depth||'–'} · ${esc(a.name)}${a.status?' · '+esc(a.status):''}</span><span>${esc(manager(a))}</span></div>`).join('')}</details>
    </article>`;
  }
  function draw() {
    if (!L) return;
    const q = el('q').value.toLowerCase().trim();
    const data = feed.players.filter(r => (!el('team').value || el('team').value===r.team) &&
      (!el('pos').value || el('pos').value===r.pos) && (!el('own').value || group(r)===el('own').value) &&
      (!q || [r.name,r.team,r.lead,manager(r),...(r.opening||[])].join(' ').toLowerCase().includes(q)));
    el('modes').innerHTML = Object.entries(labels).map(([k,v])=>`<button class="sc-btn" type="button" data-mode="${k}" aria-pressed="${k===mode}">${v}<b>${data.filter(r=>eligible(r,k)).length}</b></button>`).join('');
    const list = data.filter(r=>eligible(r,mode)).sort((a,b)=>score(b)-score(a)||a.team.localeCompare(b.team)||a.pos.localeCompare(b.pos)||(a.depth||99)-(b.depth||99));
    const open = new Set([...root.querySelectorAll('[data-sc] details[open]')].map(x=>x.parentElement.dataset.sc));
    el('count').textContent = `${list.length} ${list.length===1?'player':'players'} · ${labels[mode]}`;
    el('results').innerHTML = list.slice(0,limit).map(r=>card(r, open.has(r.id))).join('') || '<p class="lede">No matches. Try All players or reset your filters.</p>';
    el('more').hidden = list.length<=limit;
  }
  root.addEventListener('click', e=>{
    const b=e.target.closest('button');
    if (!b) return;
    if (b.dataset.save) {
      const id=b.dataset.save;
      if (saved.has(id)) saved.delete(id); else saved.add(id);
      store.set('wr-succession', JSON.stringify([...saved]));
    } else if (b.dataset.mode) {mode=b.dataset.mode;limit=24;}
    else if (b===el('more')) limit+=36;
    else if (b===el('clear')) {mode='focus';limit=24;['team','pos','own','q'].forEach(k=>el(k).value='');}
    else return;
    draw();
  });
  root.querySelectorAll('select,input').forEach(x=>x.addEventListener('input',()=>{
    limit=24;
    if(x===el('q') && x.value && mode==='focus') mode='all';
    draw();
  }));
  return function() {
    if (!L) return;
    owners = new Map();
    L.teams.forEach(t=>[...(t.rawRoster||t.roster),...(t.reserve||[]),...(t.rawTaxi||[])].forEach(id=>owners.set(String(id),t)));
    el('league').textContent = `${L.name} · ${L.live?'Sleeper rosters':'Saved rosters'}`;
    draw();
  };
})();

