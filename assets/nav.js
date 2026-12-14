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
    g.append(a(root + '/' + k + '/gear.html', k === 'haller' ? 'Planner' : 'Gear', ch === k && kind === 'gear'), ' · ', ...(k === 'haller' ? [a(root + '/haller/armory.html', 'Armory', ch === k && kind === 'armory'), ' · '] : []), a(root + '/' + k + '/runs.html' + (params.get('run') ? '?run=' + encodeURIComponent(params.get('run')) : ''), 'Runs', ch === k && kind === 'runs'));
    nav.append(g);
  });
  if (kind === 'runs') {
    const lab = document.createElement('label'); lab.textContent = 'Run '; lab.style.marginLeft = 'auto';
    const sel = document.createElement('select'); sel.setAttribute('aria-label', 'Choose a run'); lab.append(sel); nav.append(lab);
    fetch(root + '/data/runs.json').then((r) => r.json()).then((runs) => {
      const cur = params.get('run') || runs[0].id;
      runs.forEach((r) => { const o = new Option((r.label || r.date) + ' · ' + r.dungeon, r.id); if (r.id === cur) o.selected = true; sel.append(o); });
      sel.onchange = () => { location.search = '?run=' + encodeURIComponent(sel.value); };
    }).catch(() => {});
  }
  b.prepend(nav);
})();
