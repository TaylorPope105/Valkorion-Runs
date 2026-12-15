// Minimal stand-in for the Claude dashboard runtime, so the run pages work as a plain website.
// dash.data(id) returns {status, data}; dash.calc declares derived values; dash.draw(name, fn) registers a drawing,
// and dash.draw(name) redraws every element with data-draw="name". Data comes from JSON files ({rows, meta}).
(function () {
  const DRAWS = {}, CALCS = {}, CACHE = {};
  let MAP = {};
  const colors = ['#4fa2ff', '#ffb347', '#43d453', '#e86a92', '#b48cff', '#4dd0c8', '#ffd24a', '#ff7a5c', '#9fb4bd'];
  function run(name) {
    const fn = DRAWS[name]; if (!fn) return;
    if (name.startsWith('__ondata')) { try { fn(); } catch (e) { console.error('onData', e); } return; }
    document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => {
      try { fn(el); } catch (e) { console.error('draw ' + name, e); }
    });
  }
  function runAll() { Object.keys(DRAWS).forEach(run); }
  window.dash = {
    colors,
    data(id) {
      const c = CALCS[id];
      if (c) {
        const ins = c.inputs.map((i) => window.dash.data(i));
        if (ins.some((x) => x.status === 'error')) return {status: 'error', data: null};
        if (ins.some((x) => x.status !== 'ok')) return {status: 'loading', data: null};
        if (!('value' in c)) {
          try { c.value = c.fn(...ins.map((x) => x.data)); } catch (e) { console.error('calc ' + id, e); return {status: 'error', data: null}; }
        }
        return {status: 'ok', data: c.value};
      }
      const e = CACHE[id];
      if (!e) return {status: MAP[id] ? 'loading' : 'missing', data: []};
      return e;
    },
    calc(id, spec) { CALCS[id] = spec; },
    draw(name, fn) { if (fn) { DRAWS[name] = fn; return; } run(name); },
    onData(fn) { DRAWS['__ondata' + Object.keys(DRAWS).length] = fn; }
  };
  // map: {datasetId: url}
  window.dashBoot = async function (map) {
    MAP = map;
    runAll();
    await Promise.all(Object.entries(map).map(async ([id, url]) => {
      try {
        const r = await fetch(url);
        if (!r.ok) throw new Error(r.status + ' ' + url);
        const j = await r.json();
        CACHE[id] = {status: 'ok', data: Array.isArray(j) ? j : j.rows, meta: j.meta};
      } catch (e) { console.error(e); CACHE[id] = {status: 'error', data: [], message: String(e)}; }
    }));
    Object.values(CALCS).forEach((c) => { delete c.value; });
    runAll();
    let t; addEventListener('resize', () => { clearTimeout(t); t = setTimeout(runAll, 150); });
  };
})();

// Gold star under the pull number for boss pulls, on the per-pull column charts.
window.bossStars = function (g, rows) {
  const isBoss = (n) => { const q = rows.find((r) => r.n === n); return !!(q && (q.boss === true || q.boss === 'true' || (q.boss == null && q.label && q.label !== 'Trash'))); };
  g.selectAll('.tick').filter(isBoss).append('text').attr('class', 'boss-star').attr('y', 24).attr('dy', '0.71em').attr('text-anchor', 'middle')
    .style('fill', 'var(--gold)').style('font-size', '13px').text('★').append('title').text('Boss');
};
