// "Compared with last run" card for the run pages, and the run's own header details.
// Reads data/runs.json and each run's summary.json. Needs <body data-char="haller|aeneran|moray">.
(function () {
  const ch = document.body.dataset.char;
  const RUN = new URLSearchParams(location.search).get('run');
  const M = {
    haller: [
      ['hps', 'Healing per second', 'up', 1], ['healing', 'Total healing', 'up', 0], ['others_emergency_heal', 'Emergency healing others had to do', 'down', 0], ['dps', 'His damage per second', 'up', 1], ['over_pct', 'Overheal', 'down', 1, '%'],
      ['mana_low', 'Lowest mana', 'up', 0], ['renew_waste', 'Mana on wasted Renews', 'down', 0], ['shield_waste', 'Mana on shields that soaked nothing', 'down', 0],
      ['plague_mana', 'Mana on Devouring Plague', 'down', 0], ['dispels', 'Dispels cast', null, 0]],
    aeneran: [
      ['dps', 'Damage per second', 'up', 1], ['damage', 'Total damage', 'up', 0], ['flay_casts', 'Mind Flay casts', 'up', 0], ['wand_shots', 'Wand shots', 'down', 0],
      ['plague_casts', 'Devouring Plague casts', 'down', 0], ['fade_casts', 'Fades', 'up', 0], ['melee_hits', 'Melee hits on him (aggro)', 'down', 0],
      ['taken', 'Damage he took', 'down', 0], ['healer_mana', 'Healer mana spent on him', 'down', 0], ['flay_gain_left', 'Damage still left in wand time', 'down', 0]],
    zadkiel: [
      ['loose_pct', 'Mob damage on others', 'down', 1, '%'], ['loose_turned', 'Turned off him', 'down', 0], ['loose_mob_first', 'Mobs that went for someone first', 'down', 0],
      ['loose_aoe', 'Area damage on others', 'down', 0], ['avoid_pct', 'Swings avoided', 'up', 1, '%'], ['back_pct', 'Swings from behind', 'down', 1, '%'], ['lowest_hp_pct', 'Lowest health', 'up', 0, '%'], ['dps', 'His damage per second', 'up', 1]],
    moray: [
      ['dps', 'Damage per second', 'up', 1], ['damage', 'Total damage', 'up', 0], ['immune_casts', 'Casts into immune mobs', 'down', 0], ['immune_mana', 'Mana on immune mobs', 'down', 0],
      ['autoshot_gain_left', 'Damage lost to Auto Shot gaps', 'down', 0], ['low_start_pulls', 'Pulls started under 40% mana', 'down', 0], ['multishot_casts', 'Multi-Shot casts', 'up', 0],
      ['taken', 'Damage she took', 'down', 0], ['healer_mana', 'Healer mana spent on her', 'down', 0]]
  }[ch];
  if (!M) return;
  const css = document.createElement('style');
  css.textContent = `.cmp{background:var(--panel);border:1px solid var(--edge);border-radius:12px;padding:16px 18px;margin:18px 0 4px}
  .cmp h2{font-size:17px;margin:0;display:inline}.cmp summary{cursor:pointer;list-style:none;display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 14px}.cmp summary::-webkit-details-marker{display:none}.cmp summary::after{content:'Show ▾';margin-left:auto;color:var(--mute);font-size:13px}.cmp[open] summary::after{content:'Hide ▴'}.cmp[open] summary{margin-bottom:8px}.cmp .peek{color:var(--mute);font-size:13.5px;font-variant-numeric:tabular-nums}.cmp .peek .good{color:#43d453}.cmp .peek .bad{color:#ff6b5e}.cmp .sub{color:var(--mute);font-size:13px;margin:0 0 12px}
  .cmp-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}
  .cmp-i{background:var(--panel2);border:1px solid var(--edge);border-radius:10px;padding:9px 12px}
  .cmp-i .l{color:var(--mute);font-size:12.5px}.cmp-i .v{font-size:18px;font-variant-numeric:tabular-nums}
  .cmp-i .d{font-size:13px;font-variant-numeric:tabular-nums}.cmp-i .good{color:#43d453}.cmp-i .bad{color:#ff6b5e}.cmp-i .flat{color:var(--mute)}`;
  document.head.append(css);
  const fmt = (v, dp) => Number(v).toLocaleString('en-US', {maximumFractionDigits: dp, minimumFractionDigits: dp});
  fetch('../data/runs.json').then((r) => r.json()).then(async (all) => {
    const runs = all.filter((r) => !r.chars || r.chars.includes(ch));
    const i = Math.max(0, runs.findIndex((r) => r.id === (RUN || runs[0].id)));
    const cur = runs[i], prev = runs[i + 1];
    // header: title and "where" line for this run
    const who = {haller: 'Haller', aeneran: 'Aeneran', moray: 'Moray', zadkiel: 'Zadkiel'}[ch];
    const h1 = document.querySelector('.ad-title');
    if (h1) h1.textContent = h1.textContent.replace(/ in .*$/, ' in ' + cur.dungeon);
    const where = document.querySelectorAll('.ad-who dd')[1];
    if (where) where.textContent = `${cur.dungeon}, ${cur.label}: ${cur.pulls} pulls with ${cur.group.filter((g) => !g.startsWith(who)).join(', ')}`;
    const head = document.querySelector('.ad-head'); if (!head) return;
    const box = document.createElement('details'); box.className = 'cmp'; box.id = 'compare';  // collapsed by default
    const h = document.createElement('h2'); h.textContent = 'Compared with the last run';
    const sub = document.createElement('p'); sub.className = 'sub';
    const sm = document.createElement('summary'); const peek = document.createElement('span'); peek.className = 'peek'; sm.append(h, peek);
    box.append(sm, sub); head.after(box);
    if (!prev) { sub.textContent = 'This is the first logged run. Comparisons start with the next one.'; return; }
    const get = (id) => fetch('../data/runs/' + encodeURIComponent(id) + '/summary.json').then((r) => r.json());
    const [a, b] = await Promise.all([get(cur.id), get(prev.id)]);
    const A = a[ch], B = b[ch];
    if (!A || !B) { sub.textContent = 'No data for ' + who + ' in one of the two runs.'; return; }
    const dd = cur.dungeon !== prev.dungeon;
    sub.textContent = `${cur.label}${dd ? ' (' + cur.dungeon + ')' : ''} against ${prev.label}${dd ? ' (' + prev.dungeon + ')' : ''}. Green is better, red is worse. ${dd ? 'Different dungeons, so take the totals with a pinch of salt. ' : ''}Runs differ in length and group (this one ${Math.round(A.combat_s / 60)} min in combat, last one ${Math.round(B.combat_s / 60)} min), so per-second numbers are the fairest comparison.`;
    // party and dungeon context, so a swing in one person's numbers can be read against the group's
    const pv = async (id) => fetch('../data/runs/' + encodeURIComponent(id) + '/party_view.json').then((r) => (r.ok ? r.json() : null)).catch(() => null);
    const [pa, pb] = await Promise.all([pv(cur.id), pv(prev.id)]);
    if (pa && pb) {
      const pct = (x, y) => (y ? (x >= y ? '+' : '−') + Math.abs(Math.round(100 * (x - y) / y)) + '%' : '');
      const others = (g) => (g || []).map((x) => x.split(' ')[0]).filter((n) => n !== who && !n.endsWith('’s')).sort().join(',');
      const ctx = document.createElement('p'); ctx.className = 'sub'; ctx.style.marginTop = '-6px';
      ctx.textContent = `Party: ${Math.round(pa.party_dps)} damage per second against ${Math.round(pb.party_dps)} (${pct(pa.party_dps, pb.party_dps)}). `
        + `Enemy health ${Math.round(pa.enemy_health / 1000)}k against ${Math.round(pb.enemy_health / 1000)}k (${pct(pa.enemy_health, pb.enemy_health)}), ${pa.mobs_killed} kills against ${pb.mobs_killed}, `
        + `${pa.combat_min} min fighting against ${pb.combat_min}.` + (others(cur.group) !== others(prev.group) ? ' Different group, so see “The party this run” below before reading much into a drop.' : '');
      sub.after(ctx);
    }
    const grid = document.createElement('div'); grid.className = 'cmp-grid';
    M.forEach(([k, label, better, dp, unit]) => {
      if (!(k in A) || !(k in B)) return;
      const d = A[k] - B[k], it = document.createElement('div'); it.className = 'cmp-i';
      const l = document.createElement('div'); l.className = 'l'; l.textContent = label;
      const v = document.createElement('div'); v.className = 'v'; v.textContent = fmt(A[k], dp) + (unit || '');
      const dd = document.createElement('div'); dd.className = 'd';
      const cls = !better || Math.abs(d) < 1e-9 ? 'flat' : ((d > 0) === (better === 'up') ? 'good' : 'bad');
      dd.classList.add(cls);
      dd.textContent = (Math.abs(d) < 1e-9 ? 'same as' : (d > 0 ? '▲ ' : '▼ ') + fmt(Math.abs(d), dp) + (unit || '') + (B[k] ? ` (${d > 0 ? '+' : '−'}${Math.round(Math.abs(d) / Math.abs(B[k]) * 100)}%)` : '') + ' vs') + ' ' + fmt(B[k], dp) + (unit || '') + ' last run';
      it.append(l, v, dd); grid.append(it);
      if (!peek.textContent) { peek.textContent = `${label}: ${v.textContent}`; const pd = document.createElement('span'); pd.className = cls; pd.textContent = ' ' + dd.textContent.split(' vs ')[0]; peek.append(pd); }
    });
    box.append(grid);
  }).catch((e) => console.error(e));
})();
