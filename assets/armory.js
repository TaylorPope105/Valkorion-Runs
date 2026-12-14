// Renders data/gear/<char>.json (written from the armory by scripts/fetch_armory.py): header, stats, gear and talents.
(function () {
  const k = document.body.dataset.char, root = document.body.dataset.root || '..';
  const main = document.querySelector('main');
  const el = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  const css = el('style'); css.textContent = `.arm-stats{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px}.arm-stats span{background:var(--panel2);border:1px solid var(--edge);border-radius:999px;padding:3px 11px;font-size:13px}
  .arm-stats b{font-variant-numeric:tabular-nums}.gear-table .st{color:var(--mute);font-size:13px}.gear-table .set{color:var(--gold);font-size:12px}
  .specs{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px;margin-top:10px}.spec{background:var(--panel);border:1px solid var(--edge);border-radius:12px;padding:12px 16px}
  .spec h3{margin:0 0 6px;font-size:16px}.spec li{margin:4px 0}.spec .r{color:var(--gold);font-variant-numeric:tabular-nums}.spec .d{color:var(--mute);font-size:12.5px}
  h2.sec{font-family:Cinzel,Georgia,serif;margin:26px 0 10px}`;
  document.head.append(css);
  fetch(root + '/data/gear/' + k + '.json').then((r) => r.json()).then((g) => {
    main.replaceChildren();
    main.append(el('h1', null, g.name || k));
    const when = g.armoryUpdated ? 'armory updated ' + new Date(g.armoryUpdated).toLocaleString() : '';
    main.append(el('p', 'sub', [g.role || [g.spec, g.cls].filter(Boolean).join(' '), g.level ? 'level ' + g.level : '', g.race, when].filter(Boolean).join(' · ')));
    if (g.note) main.append(el('p', 'note', g.note));
    if (g.url) { const p = el('p'); const a = el('a', null, 'Open the armory page'); a.href = g.url; a.target = '_blank'; a.rel = 'noopener'; p.append(a); main.append(p); }
    if (g.stats && g.stats.length) {
      const box = el('div', 'arm-stats');
      g.stats.filter((s) => !['Movementspeed', 'Itemlevel'].includes(s.stat)).forEach((s) => { const sp = el('span'); sp.append(s.stat + ' ', el('b', null, s.value + (s.unit || ''))); box.append(sp); });
      main.append(box);
    }
    if (g.slots && g.slots.length) {
      main.append(el('h2', 'sec', 'Gear'));
      const t = el('table', 'gear-table'); const th = el('thead'); const hr = el('tr'); ['Slot', 'Item', 'Stats'].forEach((h) => hr.append(el('th', null, h))); th.append(hr); t.append(th);
      const tb = el('tbody');
      g.slots.forEach((s) => { const tr = el('tr'); tr.append(el('td', null, s.slot));
        const td = el('td', s.quality ? 'q-' + s.quality : null, s.item || '— empty —'); if (s.set) { td.append(el('br')); td.append(el('span', 'set', s.set)); } if (s.req) { td.append(el('br')); td.append(el('span', 'st', 'Requires level ' + s.req)); }
        tr.append(td, el('td', 'st', s.stats || '')); tb.append(tr); });
      t.append(tb); main.append(t);
    }
    if (g.specs && g.specs.length) {
      main.append(el('h2', 'sec', 'Talents'));
      const box = el('div', 'specs');
      g.specs.filter((s) => s.points).forEach((s) => { const c = el('section', 'spec'); c.append(el('h3', null, s.name + ' (' + s.points + ' points)'));
        const ul = el('ul'); s.talents.forEach((t) => { const li = el('li'); li.append(el('span', 'r', t.rank + ' '), t.name, el('br'), el('span', 'd', t.text)); ul.append(li); }); c.append(ul); box.append(c); });
      main.append(box);
    }
  }).catch(() => { main.append(el('p', 'note', 'No armory data yet for this character.')); });
})();
