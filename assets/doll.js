// Character-panel view of a character's gear in the style of Haller's planner.
// Tab "Current gear" comes from the armory (data/gear/<char>.json); further tabs come from a gear plan
// written by the character's own Claude (data/plans/<char>.json, format in docs/gear-plan-handoff.md).
(function () {
  const ICO={
head:'<path d="M4 15a8 8 0 0 1 16 0v4h-4v-3H8v3H4z"/>',
neck:'<path d="M6 3c0 6 2.6 9 6 9s6-3 6-9" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="16" r="3.2"/>',
shoulder:'<path d="M2 15c0-5 4.5-8 10-8s10 3 10 8l-3 2-2-3H7l-2 3z"/>',
back:'<path d="M7 3h10l3 18-8-3-8 3z"/>',
chest:'<path d="M8 3l4 2 4-2 4 4-3 3v11H7V10L4 7z"/>',
shirt:'<path d="M8 3l4 2 4-2 4 4-3 3v11H7V10L4 7z" opacity=".5"/>',
tabard:'<path d="M7 3h10v18l-5-3-5 3z"/>',
wrist:'<path d="M6 6h12v12H6z"/><path d="M6 10h12M6 14h12" stroke="#0008" stroke-width="1.5"/>',
hands:'<path d="M8 21v-7L5 10l2-1 2 2V4h2v6V3h2v7V4h2v8l2-3 2 1-3 5v6z"/>',
waist:'<path d="M2 9h20v6H2z"/><path d="M10 8h4v8h-4z" fill="none" stroke="#0009" stroke-width="1.6"/>',
legs:'<path d="M7 3h10l1 18h-4l-2-11-2 11H6z"/>',
feet:'<path d="M8 3h5v10l7 3v5H6z"/>',
f:'<circle cx="12" cy="14" r="6" fill="none" stroke="currentColor" stroke-width="2.4"/><path d="M12 3l3 4h-6z"/>',
t:'<path d="M12 2l2.6 6.4L21 9l-5 4.2L17.6 20 12 16.4 6.4 20 8 13.2 3 9l6.4-.6z"/>',
main:'<path d="M5 21 17 8" stroke="currentColor" stroke-width="2.4"/><circle cx="18" cy="6" r="3.4"/>',
off:'<circle cx="12" cy="10" r="6"/><path d="M8 18h8l-1 3H9z"/>',
ranged:'<path d="M4 20 16 8" stroke="currentColor" stroke-width="2.2"/><path d="M18 2l1.2 3.3L22 6l-2.8.7L18 10l-1.2-3.3L14 6l2.8-.7z"/>'
};
  const k = document.body.dataset.char, root = document.body.dataset.root || '..', main = document.querySelector('main');
  const L = ['head', 'neck', 'shoulder', 'back', 'chest', 'shirt', 'tabard', 'wrist'], R = ['hands', 'waist', 'legs', 'feet', 'f1', 'f2', 't1', 't2'], W = ['main', 'off', 'ranged'];
  const LABEL = {head: 'Head', neck: 'Neck', shoulder: 'Shoulder', back: 'Back', chest: 'Chest', shirt: 'Shirt', tabard: 'Tabard', wrist: 'Wrist', hands: 'Hands', waist: 'Waist', legs: 'Legs', feet: 'Feet', f1: 'Finger', f2: 'Finger', t1: 'Trinket', t2: 'Trinket', main: 'Main Hand', off: 'Off Hand', ranged: 'Ranged'};
  const MAP = {hand: 'hands', leg: 'legs', foot: 'feet', leftFinger: 'f1', rightFinger: 'f2', leftTrinket: 't1', rightTrinket: 't2', weapon: 'main', offhand: 'off'};
  const QN = {rare: 'Rare', unc: 'Uncommon', epic: 'Epic', com: 'Common', poor: 'Poor'};
  const icoFor = (s) => ICO[s] || ICO[s[0]];
  const el = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  const svg = (s) => { const t = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); t.setAttribute('viewBox', '0 0 24 24'); t.setAttribute('fill', 'currentColor'); t.setAttribute('aria-hidden', 'true'); t.innerHTML = icoFor(s); return t; };
  const lines = (stats) => String(stats || '').split(/,\s(?=[+A-Z0-9(])/).filter(Boolean);
  const totals = (items) => { const t = {}; items.forEach((it) => String((it && it.stats) || '').split(/,\s*/).forEach((l) => { const m = l.match(/^([+\-\u2212])(\d+) (.+)$/); if (m) { const k = m[3].replace(/\b(vs|Vs|VS)\b/, 'vs'); t[k] = (t[k] || 0) + (m[1] === '+' ? 1 : -1) * +m[2]; } })); return t; };
  const tip = el('div', 'tip'); tip.setAttribute('role', 'tooltip'); document.body.append(tip);
  const closeBtn = el('button', 'x', 'Close'); closeBtn.type = 'button'; closeBtn.onclick = () => hideTip();
  let pinned = null;
  const hideTip = () => { tip.classList.remove('show'); if (pinned) pinned.classList.remove('on'); pinned = null; };
  const showTip = (btn, it, slot) => {
    tip.replaceChildren(closeBtn);
    const t = el('div', 't', it.item); t.style.color = getComputedStyle(btn).getPropertyValue('--q'); tip.append(t);
    tip.append(el('div', 'row mu', LABEL[slot] + (it.quality ? ' · ' + (QN[it.quality] || '') : '') + (it.owned ? ' · owned' : '')));
    lines(it.stats).forEach((line) => tip.append(el('div', /^(Equip|Use|Chance)/.test(line) ? 'eq' : (/^Enchanted/.test(line) ? 'gold' : ''), line)));
    if (it.set) tip.append(el('div', 'gold', it.set));
    if (it.req) tip.append(el('div', 'mu', 'Requires level ' + it.req));
    if (it.source || it.why) { const s = el('div', 'src'); if (it.source) s.append(el('div', 'gold', it.source + (it.drop ? ' · ' + it.drop : ''))); if (it.why) s.append(el('div', null, it.why)); tip.append(s); }
    if (it.alternatives && it.alternatives.length) { const a = el('div', 'alts'); a.append(el('div', 'mu', 'Backups')); it.alternatives.forEach((x) => { const d = el('div', 'alt'); d.append(el('b', null, x.item), el('div', 'mu', [x.stats, x.source, x.why].filter(Boolean).join(' · '))); a.append(d); }); tip.append(a); }
    const r = btn.getBoundingClientRect(); tip.classList.add('show');
    const w = tip.offsetWidth, h = tip.offsetHeight;
    let x = r.right + 10; if (x + w > innerWidth - 8) x = Math.max(8, r.left - w - 10);
    tip.style.left = x + 'px'; tip.style.top = Math.min(Math.max(8, r.top), innerHeight - h - 8) + 'px';
  };
  Promise.all([fetch(root + '/data/gear/' + k + '.json').then((r) => r.json()), fetch(root + '/data/plans/' + k + '.json').then((r) => (r.ok ? r.json() : null)).catch(() => null)]).then(([g, plan]) => {
    const cur = {}; (g.slots || []).forEach((s) => { cur[MAP[s.key] || s.key] = s; });
    const plans = (plan && plan.plans) || [];
    main.replaceChildren();
    const head = el('div', 'band'); main.append(head);
    head.append(el('h1', null, g.name || k));
    head.append(el('p', 'sub', [g.role || [g.spec, g.cls].filter(Boolean).join(' '), g.level ? 'level ' + g.level : '', g.race].filter(Boolean).join(' · ') + '. Hover or tap a slot to see the item.'));
    let tabs = null;
    if (plans.length) {
      tabs = el('div', 'plans'); tabs.setAttribute('role', 'group'); tabs.setAttribute('aria-label', 'Choose a plan'); main.append(tabs);
      [{id: 'cur', label: 'Current gear'}, ...plans].forEach((p) => { const b = el('button', 'pbtn', p.label); b.type = 'button'; b.dataset.p = p.id; b.onclick = () => { location.hash = p.id; }; tabs.append(b); });
    }
    const holder = el('div'); main.append(holder);
    const draw = () => {
      hideTip();
      const id = plans.some((p) => p.id === location.hash.slice(1)) ? location.hash.slice(1) : 'cur';
      if (tabs) tabs.querySelectorAll('.pbtn').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.p === id)));
      const p = plans.find((x) => x.id === id);
      const by = {}; Object.keys(LABEL).forEach((s) => { by[s] = cur[s] ? Object.assign({}, cur[s], {owned: true}) : null; });
      const changed = new Set();
      // slots a plan leaves out carry over from the plan before it (the first plan starts from current gear)
      if (p) plans.slice(0, plans.indexOf(p) + 1).forEach((q) => Object.entries(q.slots || {}).forEach(([s, it]) => { if (s in LABEL) by[s] = it.item ? it : null; }));
      if (p) Object.keys(LABEL).forEach((s) => { if (((by[s] || {}).item || '') !== ((cur[s] || {}).item || '')) changed.add(s); });
      const doll = el('div', 'doll'); const grid = el('div', 'grid'); doll.append(grid);
      const slotBtn = (slot) => {
        const it = by[slot]; const b = el('button', 'slot' + (it && it.item ? '' : ' empty')); b.type = 'button';
        if (it && it.item) b.classList.add('arm-q-' + (it.quality || 'com'));
        const ic = el('span', 'ico'); ic.append(svg(slot)); const tx = el('span', 'txt');
        const sub = it && it.item ? (p ? (changed.has(slot) ? '▲ ' : '') + LABEL[slot] + (it.source ? ' · ' + it.source : (it.owned ? ' · owned' : '')) : LABEL[slot] + (it.req ? ' · level ' + it.req : '')) : 'Empty';
        tx.append(el('span', 'nm', it && it.item ? it.item : LABEL[slot]), el('span', 'sl' + (p && changed.has(slot) ? ' up' : ''), sub));
        b.append(ic, tx);
        if (it && it.item) {
          b.onmouseenter = () => { if (!pinned) showTip(b, it, slot); }; b.onmouseleave = () => { if (!pinned) hideTip(); };
          b.onfocus = () => showTip(b, it, slot); b.onblur = () => { if (!pinned) hideTip(); };
          b.onclick = () => { if (pinned === b) { hideTip(); return; } if (pinned) pinned.classList.remove('on'); pinned = b; b.classList.add('on'); showTip(b, it, slot); };
        }
        return b;
      };
      const left = el('div', 'col'); L.forEach((s) => left.append(slotBtn(s)));
      const right = el('div', 'col right'); R.forEach((s) => right.append(slotBtn(s)));
      const mid = el('div', 'mid'); mid.append(el('h3', null, p ? p.label : 'Current gear'));
      if (p) mid.append(el('div', 'lvl', [p.level ? 'Level ' + p.level : '', plan.author ? 'from ' + plan.author : '', plan.updated ? 'updated ' + plan.updated : ''].filter(Boolean).join(' · ')));
      else mid.append(el('div', 'lvl', 'From the armory' + (g.armoryUpdated ? ', updated ' + new Date(g.armoryUpdated).toLocaleString() : '')));
      const tNow = totals(Object.values(cur)), tShow = totals(Object.values(by));
      const dl = el('dl', 'stats');
      if (!p) (g.stats || []).filter((s) => ['Health', 'Mana'].includes(s.stat)).forEach((s, i) => { const d = el('div', i === 0 ? 'big' : null); d.append(el('dt', null, s.stat), el('dd', null, String(s.value))); dl.append(d); });
      Object.entries(tShow).sort((a, b) => b[1] - a[1]).forEach(([n, v]) => { const d = el('div'); const dd = el('dd', null, (v < 0 ? '' : '+') + v);
        if (p) { const diff = v - (tNow[n] || 0); if (diff) dd.append(' ', el('span', 'tot', '(' + (diff > 0 ? '+' : '') + diff + ')')); }
        d.append(el('dt', null, n), dd); dl.append(d); });
      if (p) Object.keys(tNow).filter((n) => !(n in tShow)).forEach((n) => { const d = el('div'); const dd = el('dd', null, '+0'); dd.append(' ', el('span', 'tot', '(−' + tNow[n] + ')')); d.append(el('dt', null, n), dd); dl.append(d); });
      mid.append(dl, el('div', 'basel', p ? 'Totals add up the plan’s tooltips; numbers in brackets are the change from current gear. ▲ marks a slot that changes.' : 'Gear totals add up the item tooltips (enchants not included). Health and mana are the armory’s own numbers.'));
      if (p && p.summary) mid.append(el('div', null, p.summary));
      if (p && p.route && p.route.length) { const ol = el('ol', 'route'); p.route.forEach((r) => ol.append(el('li', null, r))); mid.append(ol); }
      if (!p && g.url) { const d = el('div', 'basel'); const a = el('a', null, 'Open the armory page'); a.href = g.url; a.target = '_blank'; a.rel = 'noopener'; d.append(a); mid.append(d); }
      grid.append(left, mid, right);
      const weap = el('div', 'weap'); W.forEach((s) => { if (s !== 'off' || by.off) weap.append(slotBtn(s)); }); doll.append(weap);
      holder.replaceChildren(doll);
      if (!p && g.specs && g.specs.some((s) => s.points)) {
        const sec = el('div', 'band'); sec.append(el('h2', null, 'Talents'));
        const box = el('div', 'specs');
        g.specs.filter((s) => s.points).forEach((s) => { const c = el('section', 'spec'); c.append(el('h3', null, s.name + ' (' + s.points + ' points)'));
          const ul = el('ul'); s.talents.forEach((t) => { const li = el('li'); li.append(el('span', 'r', t.rank + ' '), t.name, el('br'), el('span', 'd', t.text)); ul.append(li); }); c.append(ul); box.append(c); });
        sec.append(box); holder.append(sec);
      }
    };
    addEventListener('hashchange', draw); draw();
  }).catch(() => { main.append(el('p', 'note', 'No armory data yet for this character.')); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hideTip(); });
  document.addEventListener('click', (e) => { if (pinned && !e.target.closest('.slot') && !e.target.closest('.tip')) hideTip(); });
})();
