// Only CTESPN has these placement rules. Keep anonymous leagues on their own settings.
function applyPlacement(raw, teams) {
  const n = teams.length;
  if (String(raw.league.league_id) !== M.leagueId || n !== 12 || M.throughWeek < 14) return;
  const rows = raw.matchups || {}, bracket = raw.bracket || [];
  const pairs = [[17,1,1],[17,2,3],[16,3,5]];
  const placements = pairs.map(([week, mid, place]) => {
    const game = bracket.find(g => Number(g.p) === place);
    const sides = (rows[week] || []).filter(a => a[1] === mid);
    const ids = game?.t1 && game?.t2 ? [+game.t1,+game.t2] : sides.map(a => a[0]);
    // Never settle a live matchup from an interim points lead.
    let winner = null;
    if (M.throughWeek >= week) {
      if (game?.w && game?.l && ids.includes(+game.w) && ids.includes(+game.l)) winner = +game.w;
      else if (sides.length === 2 && sides.every(a=>ids.includes(a[0]) && Number.isFinite(a[2])) && sides[0][2] !== sides[1][2])
        winner = sides[0][2] > sides[1][2] ? sides[0][0] : sides[1][0];
    }
    return {ids,winner,place};
  });
  const field = new Set(placements.flatMap(p=>p.ids));
  if (field.size !== 6 || placements.some(p=>p.ids.length!==2) || teams.filter(t=>field.has(t.rid)).length!==6) return;
  const set = (id, slots) => {
    const t = teams.find(x=>x.rid===id);
    t.sim.slotP = Array.from({length:n},(_,j)=>slots.includes(j+1)?1/slots.length:0);
    t.sim.placement = true;
  };
  teams.filter(t=>!field.has(t.rid)).sort((a,b)=>a.w+a.tie/2-b.w-b.tie/2 || a.pf-b.pf)
    .forEach((t,i)=>set(t.rid,[i+1]));
  for (const {ids,winner,place} of placements) {
    const high = n+1-place;
    for (const id of ids) set(id, winner ? [id===winner ? high : high-1] : [high-1,high]);
  }
}

async function renewedLeague(raw) {
  // Only follow a verified successor of the default league. Never guess by name.
  if (!OFFSEASON || String(raw.league.league_id) !== M.leagueId) return null;
  const uid = raw.users.find(u=>u.display_name===M.me)?.user_id;
  if (!uid) return null;
  const ls = await getJ(API+'/user/'+uid+'/leagues/nfl/'+(M.season+1));
  const matches = (ls||[]).filter(l=>String(l.previous_league_id)===M.leagueId && renewal(l));
  if (matches.length !== 1) return null;
  const next = await fetchLeagueRaw(matches[0].league_id);
  if (String(next.league.previous_league_id)!==M.leagueId || !renewal(next.league) ||
      next.rosters?.length!==raw.rosters.length || !next.rosters.some(r=>r.players?.length)) return null;
  return next;
}

function renderOffseason(el) {
  const t = L.teamBy.get(ME);
  const picks = t.picks.map(k=>L.pickById.get(k)).filter(k=>k.season===2027).sort((a,b)=>a.round-b.round||a.exp-b.exp);
  const yr = L.renewed ? 2027 : 2026;
  el.innerHTML = `<div><h2>2027 offseason</h2>
    <p class="lede keep">${esc(t.label)} · ${yr} rosters · ${L.live?'Live from Sleeper':'Saved snapshot'} · ${modeChip(t.mode)}</p></div>
    <div class="grid2"><div class="panel"><h3>Projected lineup</h3>
    <div class="stats">${[1,2].map(h=>`<div class="stat"><div class="k">${2026+h} PPG</div><div class="v">${f1(lineupPts(t.roster,h))}</div></div>`).join('')}</div>
    <div>Player values count 2027–31. Picks add future value only. Rookies without projections are excluded.</div>
    <a href="#trade">Compare trades</a></div>
    <div class="panel"><h3>2027 picks remaining</h3>
    ${picks.map(k=>`<div class="row"><b>${ord(k.round)} · ${slotLabel(k)}</b> ${esc(k.orig)} · ${f0(k.rb)} future value</div>`).join('') ||
      (L.hideDraft?'Draft complete or live selections unavailable.':'No remaining 2027 picks.')}
    <a href="#picks">View order and pick owners</a></div></div>
    <div class="panel"><h3>Find your next addition</h3><div>Compare depth, workload with the incumbent playing and market cost.</div>
    <a href="#succession-expanded">Open Succession Expanded</a></div>
    <p class="lede keep">${PREVIEW?'Week 17 is still open. The offseason preview excludes the final game from trade values.':'The 2026 fantasy season is closed.'} ${L.renewed?'Sleeper renewal loaded.':'The default league switches when Sleeper links a 2027 renewal.'}</p>`;
}
