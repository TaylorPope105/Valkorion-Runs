// "The party this run" card on the Dungeons pages: everyone's damage and share, party totals, dungeon size and boss times.
// Reads data/runs.json and data/runs/<id>/party_view.json. Needs <body data-char>.
(function () {
  const ch = document.body.dataset.char;
  const NAME = {haller: 'Haller', aeneran: 'Aeneran', moray: 'Moray', zadkiel: 'Zadkiel'}[ch];
  const css = document.createElement('style');
  css.textContent = `.pty{background:var(--panel);border:1px solid var(--edge);border-radius:12px;padding:16px 18px;margin:14px 0 4px}
  .pty h2{font-size:17px;margin:0 0 2px}.pty .sub{color:var(--mute);font-size:13px;margin:0 0 12px;line-height:1.5}
  .pty-facts{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}.pty-facts div{background:var(--panel2);border:1px solid var(--edge);border-radius:10px;padding:7px 12px}
  .pty-facts small{display:block;color:var(--mute);font-size:12px}.pty-facts b{font-size:17px;font-weight:600;font-variant-numeric:tabular-nums}
  .pty-rows{display:grid;gap:6px}.pty-r{display:grid;grid-template-columns:150px 1fr 150px;align-items:center;gap:10px;font-size:14px}
  .pty-r .bar{height:14px;border-radius:4px;background:#5c7a88}.pty-r.me .bar{background:var(--gold)}.pty-r.me .nm{color:var(--gold);font-weight:600}
  .pty-r.pet .nm{padding-left:14px;color:var(--mute)}.pty-r.pet .bar{opacity:.65}
  .pty-r .v{font-variant-numeric:tabular-nums;color:var(--mute);text-align:right}.pty-r .v b{color:var(--ink);font-weight:500}
  .pty-more{color:var(--mute);font-size:13px;margin-top:12px;line-height:1.6}.pty-more b{color:var(--ink);font-weight:500}`;
  document.head.append(css);
  const f = (n) => Number(n).toLocaleString('en-US');
  const E = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  fetch('../data/runs.json').then((r) => r.json()).then(async (all) => {
    const runs = all.filter((r) => !r.chars || r.chars.includes(ch));
    const q = new URLSearchParams(location.search).get('run');
    const cur = runs.find((r) => r.id === q) || runs[0];
    const d = await fetch('../data/runs/' + encodeURIComponent(cur.id) + '/party_view.json').then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (!d) return;
    const box = E('section', 'pty'); box.id = 'party';
    box.append(E('h2', null, 'The party this run'));
    box.append(E('p', 'sub', 'Everyone splits the same pool of enemy health, so one player’s damage per second rises and falls with who else is in the group and how big the dungeon was.'));
    const facts = E('div', 'pty-facts');
    [['Fighting', d.combat_min + ' min'], ['Start to finish', d.start_to_finish_min + ' min'], ['Pulls', d.pulls], ['Mobs killed', d.mobs_killed],
     ['Enemy health', f(Math.round(d.enemy_health / 1000)) + 'k'], ['Party damage per second', f(Math.round(d.party_dps))],
     ['Deaths', Object.keys(d.deaths).length ? Object.entries(d.deaths).map(([k, v]) => k + (v > 1 ? ' ×' + v : '')).join(', ') : 'none']]
      .forEach(([l, v]) => { const x = E('div'); x.append(E('small', null, l), E('b', null, String(v))); facts.append(x); });
    box.append(facts);
    const rows = E('div', 'pty-rows'), dm = d.players.filter((p) => p.share >= 0.5).sort((a, b) => b.damage - a.damage), top = dm[0] ? dm[0].damage : 1;
    rows.setAttribute('role', 'list'); rows.setAttribute('aria-label', 'Damage by player');
    dm.forEach((p) => {
      const mine = p.name === NAME || p.name === NAME + "'s pet";
      const r = E('div', 'pty-r' + (mine ? ' me' : '') + (p.pet ? ' pet' : '')); r.setAttribute('role', 'listitem');
      const bw = E('div'); const bar = E('div', 'bar'); bar.style.width = Math.max(1, 100 * p.damage / top) + '%'; bw.append(bar);
      const v = E('div', 'v'); v.append(E('b', null, f(Math.round(p.dps)) + '/s'), ' · ' + p.share.toFixed(0) + '%');
      r.append(E('div', 'nm', p.name), bw, v); rows.append(r);
    });
    box.append(rows);
    const more = E('div', 'pty-more');
    const healers = d.players.filter((p) => p.healing > 2000).sort((a, b) => b.healing - a.healing);
    if (healers.length) { more.append('Healing: '); healers.forEach((p, i) => { more.append((i ? ', ' : ''), E('b', null, p.name), ` ${f(p.healing)} (${f(Math.round(p.hps))}/s)`); }); more.append('. '); }
    if (d.bosses.length) { more.append(E('br'), 'Bosses: '); d.bosses.forEach((b, i) => { more.append((i ? ', ' : ''), E('b', null, b.name), ' ' + (b.secs != null ? b.secs + ' s' : '?') + (b.kill === false ? ' (wipe)' : '')); }); more.append('.'); }
    box.append(more);
    const oh = d.other_healing;
    if (oh && d.main_healer) {
      const x = E('div', 'pty-more');
      const em = (oh.sources || []).filter((o) => o.kind === 'emergency'), bi = (oh.sources || []).filter((o) => o.kind === 'builtin');
      const flag = oh.emergency_pct >= 3;
      const head = E('b', null, 'Healing from anyone but ' + d.main_healer + ': '); if (flag) head.style.color = '#ffb347';
      x.append(head);
      if (!em.length) x.append('no emergency healing (no potions, healthstones, bandages or other players having to heal). ');
      else { x.append(`emergency ${f(oh.emergency)} (${oh.emergency_pct}% of the healing): `); em.forEach((o, i) => x.append(i ? ', ' : '', E('b', null, o.name), ` ${o.spell} ${f(o.amount)}`)); x.append('. '); }
      if (bi.length) { x.append(`Built-in self-healing ${f(oh.builtin)}: `); bi.slice(0, 4).forEach((o, i) => x.append(i ? ', ' : '', `${o.name} ${o.spell} ${f(o.amount)}`)); x.append('.'); }
      box.append(x);
    }
    if ((d.starters || []).length) {
      const st = E('div', 'pty-more');
      st.append(E('b', null, 'Who started on mobs, other than the tank'), ` (${d.tank} opened on ${d.tank_opened}): `);
      d.starters.filter((x) => x.opened + x.added > 0 && !/’s pet$|'s pet$/.test(x.name) || x.opened > 0).forEach((x, i) => {
        st.append(i ? '; ' : '', E('b', null, x.name), ` started ${x.opened} before ${d.tank} was fighting and was first on ${x.added} more mid-fight`);
        if (x.spells.length) st.append(` (mostly ${x.spells.filter((sp) => sp && sp !== '0000000000000000').join(', ') || 'melee'})`);
      });
      st.append('. A mob someone else starts on tends to go for them instead of the tank.');
      box.append(st);
    }
    const anchor = document.getElementById('compare') || document.querySelector('.ad-head');
    if (anchor) anchor.after(box);
  });
})();
