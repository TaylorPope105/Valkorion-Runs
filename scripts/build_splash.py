# Builds data/splash.json for the front page: each player's biggest Next Gear upgrade, and the best place
# for the group to go (the place whose upgrades add up to the most, across everyone it helps).
# Reads data/plans/<name>.json (first plan = Next Gear) and data/gear/<name>.json (what they wear now).
# Gain for each upgrade, in order of preference:
#   1. the plan's own gain_pct;
#   2. for Haller, the gear planner's own run simulation (haller/gear.html, scored in a headless browser):
#      sustainable healing per second with that one item swapped in, against current gear;
#   3. an "About +X%" / "X% better" figure in the plan's why text.
# Usage: python3 scripts/build_splash.py
import json, os, re, sys, threading, functools, datetime
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CHARS = [('haller', 'Haller', 'Healing priest', 'sustainable healing per second over a run'),
         ('aeneran', 'Aeneran', 'Shadow priest', 'damage per second'),
         ('moray', 'Moray', 'Hunter', 'damage per second')]
norm = lambda s: re.sub(r"[^a-z0-9']+", ' ', str(s or '').lower().replace('’', "'")).strip()

def load(p):
    p = os.path.join(ROOT, p)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None

# ---- where an item comes from -------------------------------------------------------------
PLACES = ['City of Dalaran', 'Gnomeregan', 'Razorfen Kraul', 'Razorfen Downs', 'Blackfathom Deeps', 'Shadowfang Keep', 'The Stockade',
          'The Drowned City', 'Uldaman', "Zul'Farrak", "Krol'dok Stronghold", 'Excavation Site: Wetlands', 'Duskwood', 'Badlands',
          'Stormwind', 'Ironforge', 'Wetlands', 'Menethil Harbor']
DUNGEONS = {'City of Dalaran', 'Gnomeregan', 'Razorfen Kraul', 'Razorfen Downs', 'Blackfathom Deeps', 'Shadowfang Keep', 'The Stockade',
            'The Drowned City', 'Uldaman', "Zul'Farrak", "Krol'dok Stronghold", 'Excavation Site: Wetlands'}
def place_of(src):
    s = str(src or '').replace('’', "'")
    if re.search(r'auction house|crafted|world drop', s, re.I): return 'Auction house', 'buy'
    if re.search(r'Theramore|Bryanna', s): return 'Theramore Expeditionary Force vendor', 'vendor'
    m = re.search(r'Scarlet Monastery\W*(Library|Graveyard|Armory|Cathedral)?', s)
    if m: return 'Scarlet Monastery' + (': ' + m.group(1) if m.group(1) else ''), 'dungeon'
    for p in PLACES:
        if p.lower() in s.lower(): return p, ('dungeon' if p in DUNGEONS else 'zone')
    return s or 'Unknown', 'other'
def how_of(src):
    s = str(src or '')
    if re.search(r'\bquest\b', s, re.I): return 'quest'
    if re.search(r'rare spawn|\(rare\)', s, re.I): return 'rare spawn'
    if re.search(r'auction|crafted|world drop', s, re.I): return 'buy'
    if re.search(r'vendor|Bryanna', s, re.I): return 'vendor'
    return 'drop'
def pct_from_why(why):
    m = re.search(r'[Aa]bout \+?([\d.]+)%', why or '') or re.search(r'([\d.]+)% (better|over)', why or '')
    return float(m.group(1)) if m else None

# ---- Haller: score with the planner's own simulation --------------------------------------
def haller_sim():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('Playwright not installed: Haller gains fall back to the plan text.'); return {}
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    out = {}
    try:
        with sync_playwright() as pw:
            kw = {'executable_path': '/usr/bin/google-chrome'} if os.path.exists('/usr/bin/google-chrome') and not os.environ.get('CI') else {}
            b = pw.chromium.launch(**kw); pg = b.new_page()
            pg.route(re.compile(r'^https?://(?!127\.0\.0\.1)'), lambda r: r.abort())  # page works offline; skip fonts
            pg.goto(f'http://127.0.0.1:{srv.server_address[1]}/haller/gear.html')
            pg.wait_for_function('window.__plannerReady === true', timeout=20000)
            out = pg.evaluate('''() => {
              const {PLANS, I, rawTotals, charOf, sustain, readSim} = window.__planner, sc = readSim();
              const next = Object.keys(PLANS).find((k) => k !== 'cur' && PLANS[k].label === 'Next Gear') || 'lvl27';
              const C = PLANS.cur.P, N = PLANS[next].P, score = (P) => { PLANS.__t = {P}; const v = sustain(charOf(rawTotals('__t')), sc); delete PLANS.__t; return v; };
              const base = score(C), res = {_base: base};
              Object.keys(N).forEach((k) => { if (!N[k].b || (C[k] && C[k].b === N[k].b)) return;
                // a ring or trinket replaces whichever of the pair it beats by most
                const pair = {f1: 'f2', f2: 'f1', t1: 't2', t2: 't1'}[k], tries = [k].concat(pair && !(C[pair] && C[pair].b === N[k].b) ? [pair] : []);
                res[k] = {item: (I[N[k].b] || {}).n, pct: Math.max(...tries.map((s) => 100 * (score({...C, [s]: N[k]}) / base - 1)))}; });
              return res; }''')
            b.close()
    except Exception as e:
        print('Haller simulation skipped:', e)
    finally:
        srv.shutdown()
    return out

# ---- build ----------------------------------------------------------------------------------
people, upgrades = [], []
sim = None
for key, name, role, metric in CHARS:
    plan = load(f'data/plans/{key}.json'); gear = load(f'data/gear/{key}.json') or {}
    wearing = {norm(s.get('item')) for s in gear.get('slots', [])}
    person = dict(key=key, name=name, role=role, metric=metric, level=gear.get('level'), has_plan=bool(plan), top=None, count=0)
    people.append(person)
    if not plan: continue
    first = plan['plans'][0]
    if key == 'haller' and sim is None: sim = haller_sim()
    for slot, s in (first.get('slots') or {}).items():
        it = s.get('item')
        if not it or norm(it) in wearing: continue
        gain, basis = None, None
        if isinstance(s.get('gain_pct'), (int, float)): gain, basis = float(s['gain_pct']), 'plan'
        elif key == 'haller' and sim and slot in sim and norm(sim[slot]['item']) == norm(it): gain, basis = sim[slot]['pct'], 'planner sim'
        elif pct_from_why(s.get('why')) is not None: gain, basis = pct_from_why(s.get('why')), 'plan text'
        if gain is not None and gain <= 0: continue  # not an upgrade any more (current gear already as good)
        place, kind = place_of(s.get('source'))
        upgrades.append(dict(who=key, name=name, slot=slot, item=it, quality=s.get('quality', ''), source=s.get('source', ''), drop=s.get('drop', ''),
                             req=s.get('req'), owned=bool(s.get('owned')), gain=round(gain, 1) if gain is not None else None, basis=basis,
                             place=place, kind=kind, how=how_of(s.get('source')), why=s.get('why', '')))
for p in people:
    mine = [u for u in upgrades if u['who'] == p['key']]
    p['count'] = len(mine)
    ranked = sorted([u for u in mine if u['gain'] is not None], key=lambda u: -u['gain'])
    # no gains at all: take the one the plan calls the biggest, else the first listed
    p['top'] = ranked[0] if ranked else (next((u for u in mine if re.search(r'biggest', u.get('why', ''), re.I)), None) or (mine[0] if mine else None))
    p['total'] = round(sum(u['gain'] or 0 for u in mine), 1)
# places: everything not already owned and not bought
by = {}
for u in upgrades:
    if u['owned'] or u['kind'] == 'buy': continue
    b = by.setdefault(u['place'], dict(place=u['place'], kind=u['kind'], items=[], players=[], gain=0.0))
    b['items'].append(u); b['gain'] += u['gain'] or 0
    if u['name'] not in b['players']: b['players'].append(u['name'])
places = sorted(by.values(), key=lambda b: (-len(b['players']), -b['gain'], -len(b['items'])))
for b in places:
    b['gain'] = round(b['gain'], 1)
    b['per_player'] = {n: round(sum(u['gain'] or 0 for u in b['items'] if u['name'] == n), 1) for n in b['players']}
buys = sorted([u for u in upgrades if u['kind'] == 'buy' and not u['owned']], key=lambda u: -(u['gain'] or 0))
out = dict(built=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), people=people, places=places[:6], buys=buys,
           note='Gains are each item alone, against what the player wears now. Healer gains are sustainable healing per second over a run; damage dealers’ are damage per second.')
json.dump(out, open(os.path.join(ROOT, 'data', 'splash.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
for p in people:
    t = p['top']; print(f"{p['name']}: {p['count']} upgrades" + (f"; top {t['item']} +{t['gain']}% ({t['basis']}) at {t['place']}" if t else ' (no plan)'))
for b in places[:4]: print(f"  {b['place']}: {', '.join(b['players'])}  total +{b['gain']}%  ({len(b['items'])} items)")
