// Data files (data/*.json) change after every run or armory refresh, so always re-check them with the server
// (a quick 'has this changed?' that usually costs nothing) instead of using a browser-cached copy.
(function () {
  if (window.__dataNoCache) return; window.__dataNoCache = true;
  const f = window.fetch.bind(window);
  window.fetch = (input, init) => {
    const url = typeof input === 'string' ? input : (input && input.url) || '';
    if (/(^|\/)data\/.*\.json(\?|$)/.test(url)) init = Object.assign({cache: 'no-cache'}, init || {});
    return f(input, init);
  };
})();
// Builds the top navigation bar and the run picker. Reads data-root, data-char and data-kind from <body>.
(function () {
  const b = document.body, root = b.dataset.root || '.', ch = b.dataset.char || '', kind = b.dataset.kind || '';
  const params = new URLSearchParams(location.search);
  const nav = document.createElement('nav'); nav.className = 'site-nav'; nav.setAttribute('aria-label', 'Site');
  const a = (href, text, cur) => { const x = document.createElement('a'); x.href = href; x.textContent = text; if (cur) x.setAttribute('aria-current', 'page'); return x; };
  const brand = a(root + '/index.html', 'Valkorion'); brand.className = 'brand'; nav.append(brand);
  const CH = [['haller', 'Haller'], ['aeneran', 'Aeneran'], ['moray', 'Moray']];
  CH.forEach(([k, n]) => {
    const g = document.createElement('span'); g.className = 'grp'; g.append(n + ': ');
    g.append(a(root + '/' + k + '/gear.html', 'Gear', ch === k && kind === 'gear'), ' · ', a(root + '/' + k + '/runs.html' + (params.get('run') ? '?run=' + encodeURIComponent(params.get('run')) : ''), 'Dungeons', ch === k && kind === 'runs'));
    nav.append(g);
  });
  [['zadkiel', 'Zadkiel']].forEach(([k, n]) => { const g = document.createElement('span'); g.className = 'grp'; g.append(n + ' (alt): ', a(root + '/' + k + '/runs.html', 'Dungeons', ch === k && kind === 'runs')); nav.append(g); });
  { const t = a(root + '/trends.html', 'Trends', kind === 'trends'); const g = document.createElement('span'); g.className = 'grp'; g.append(t); nav.append(g); }
  if (kind === 'runs') {
    const lab = document.createElement('label'); lab.textContent = 'Run '; lab.style.marginLeft = 'auto';
    const sel = document.createElement('select'); sel.setAttribute('aria-label', 'Choose a run'); lab.append(sel); nav.append(lab);
    fetch(root + '/data/runs.json').then((r) => r.json()).then((all) => {
      const runs = all.filter((r) => !r.chars || r.chars.includes(ch));  // runs this character was in
      const cur = runs.some((r) => r.id === params.get('run')) ? params.get('run') : runs[0].id;
      runs.forEach((r) => { const o = new Option((r.label || r.date) + ' · ' + r.dungeon, r.id); if (r.id === cur) o.selected = true; sel.append(o); });
      sel.onchange = () => { location.search = '?run=' + encodeURIComponent(sel.value); };
      // big run buttons at the top of the page
      const css = document.createElement('style');
      css.textContent = `.runbar{max-width:1180px;margin:18px auto 0;padding:0 18px}.runbar h2{font:600 13px/1.2 Inter,system-ui,sans-serif;color:var(--mute);text-transform:uppercase;letter-spacing:.05em;margin:0 0 8px}
      .runbar .list{display:flex;flex-wrap:wrap;gap:8px}.runbar a{display:grid;gap:2px;min-width:200px;padding:9px 14px;border-radius:10px;border:1px solid var(--edge);background:var(--panel);color:var(--ink);text-decoration:none}
      .runbar a:hover{border-color:var(--mute)}.runbar a[aria-current="true"]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
      .runbar b{font-weight:600}.runbar small{opacity:.75;font-size:12.5px}`;
      document.head.append(css);
      const bar = document.createElement('section'); bar.className = 'runbar'; bar.setAttribute('aria-label', 'Runs');
      // only the five newest as buttons (plus the open run if it's older); the rest stay in the Run menu
      const shown = runs.filter((r, i) => i < 5 || r.id === cur);
      const h = document.createElement('h2'); h.textContent = runs.length > 5 ? `Latest runs (older ones in the Run menu, top right)` : 'Choose a run';
      const list = document.createElement('div'); list.className = 'list';
      shown.forEach((r) => { const x = document.createElement('a'); x.href = '?run=' + encodeURIComponent(r.id); if (r.id === cur) x.setAttribute('aria-current', 'true');
        const t = document.createElement('b'); t.textContent = (r.label || r.date) + ' · ' + r.dungeon;
        const sm = document.createElement('small'); sm.textContent = r.pulls + ' pulls · ' + r.minutes + ' min · ' + ((names) => { const ours = names.filter((n) => ['Haller', 'Aeneran', 'Moray', 'Zadkiel'].includes(n)); const rest = names.length - ours.length; return ours.join(' + ') + (rest ? ` + ${rest} other${rest > 1 ? 's' : ''}` : ''); })((r.group || []).map((g) => g.split(' ')[0]));
        x.append(t, sm); list.append(x); });
      bar.append(h, list);
      const m = document.querySelector('main'); if (m) m.before(bar);
    }).catch(() => {});
  }
  b.prepend(nav);
})();
