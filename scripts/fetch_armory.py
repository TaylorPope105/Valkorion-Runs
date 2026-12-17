# Reads each character's WoW Forever armory page and writes data/gear/<name>.json (gear, stats, talents),
# plus the raw page data in data/gear/raw/<name>.json so the format can be checked.
# The armory puts its data in window.characterProfileInitialState. A plain download is tried first;
# if the data isn't in the page's HTML, a headless Chromium (Playwright) loads the page and reads it.
# Run by .github/workflows/armory.yml on a schedule; can also be run by hand: python3 scripts/fetch_armory.py
import json, os, re, sys, urllib.request, datetime

CHARS = {'haller': 'haller-valkorion', 'aeneran': 'aeneran-valkorion', 'moray': 'moray-valkorion'}
# Other players we compare against (another hunter or shadow priest in a run) are read ONCE, as a snapshot close to the
# run, not kept up to date: data/gear/others.json is a queue, {"angelic": {"slug": "angelic-morningstar",
# "runs": ["2026-12-16-1445-sm-gy/aeneran"], "me": "aeneran"}}. Each queued player is written, with our own character
# as read at the same moment, to data/runs/<run>/<char>/gear_snapshot.json, then removed from the queue.
_o = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'gear', 'others.json')
QUEUE = {k: v for k, v in (json.load(open(_o)) if os.path.exists(_o) else {}).items() if isinstance(v, dict)}
CHARS.update({k: v['slug'] for k, v in QUEUE.items()})
RUNS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'runs')
URL = 'https://worldofwarcraft.blizzard.com/en-us/forever/us/armory/character/{}'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'gear')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'

def from_html(html):
    m = re.search(r'characterProfileInitialState\s*=\s*(\{.*?\});\s*(?:</script>|window\.)', html, re.S)
    if not m: return None
    try: return json.loads(m.group(1))
    except ValueError: return None

def plain(slug):
    req = urllib.request.Request(URL.format(slug), headers={'User-Agent': UA, 'Accept-Language': 'en-US'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return from_html(r.read().decode('utf-8', 'replace'))

def browser(slugs):
    from playwright.sync_api import sync_playwright
    got = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(user_agent=UA)
        for k, slug in slugs.items():
            try:
                pg.goto(URL.format(slug), wait_until='networkidle', timeout=90000)
                pg.wait_for_timeout(3000)
                got[k] = pg.evaluate('() => window.characterProfileInitialState || null')
            except Exception as e:
                print(k, 'browser failed:', e)
        b.close()
    return got

ORDER = ['head', 'neck', 'shoulder', 'back', 'chest', 'shirt', 'tabard', 'wrist', 'hand', 'waist', 'leg', 'foot',
         'leftFinger', 'rightFinger', 'leftTrinket', 'rightTrinket', 'weapon', 'offhand', 'ranged']
NICE = {'neck': 'Neck', 'leftFinger': 'Ring 1', 'rightFinger': 'Ring 2', 'leftTrinket': 'Trinket 1', 'rightTrinket': 'Trinket 2'}
QUAL = {'POOR': 'poor', 'COMMON': 'com', 'UNCOMMON': 'unc', 'RARE': 'rare', 'EPIC': 'epic', 'LEGENDARY': 'leg'}

def item_lines(it):
    lines = []
    w = it.get('weapon') or {}
    if w:
        lines.append(' '.join(x for x in [(w.get('damage') or {}).get('display_string'), (w.get('attack_speed') or {}).get('display_string'), (w.get('dps') or {}).get('display_string')] if x))
    if (it.get('armor') or {}).get('display', {}).get('display_string'): lines.append(it['armor']['display']['display_string'])
    lines += [(s.get('display') or {}).get('display_string', '') for s in it.get('stats') or []]
    lines += [e.get('display_string', '') for e in it.get('enchantments') or []]
    lines += [sp.get('description', '') for sp in it.get('spells') or []]
    return [x for x in lines if x]

def normalise(k, raw):
    c = raw['character']
    gear = c.get('gear') or {}
    slots = []
    for key in ORDER + [x for x in gear if x not in ORDER]:
        it = gear.get(key)
        if not it:
            if key in NICE: slots.append(dict(key=key, slot=NICE[key], item='', quality='', stats=''))
            continue
        slots.append(dict(key=key, slot=(it.get('slot') or {}).get('name', key), item=it.get('name', ''), quality=QUAL.get((it.get('quality') or {}).get('type'), 'com'),
                          id=(it.get('item') or {}).get('id') or it.get('id'), stats=', '.join(item_lines(it)),
                          set=(it.get('set') or {}).get('display_string') or ((it.get('set') or {}).get('item_set') or {}).get('name', ''),
                          req=((it.get('requirements') or {}).get('level') or {}).get('value')))
    stats = []
    for grp in (c.get('stats') or {}).values():
        if not isinstance(grp, dict): continue
        for lst in grp.values():
            for s in lst if isinstance(lst, list) else []:
                v = s.get('value') or {}
                if v.get('type') == 'RANGE': val = f"{round(v['min']['value'])}–{round(v['max']['value'])}"
                elif 'value' in v: val = round(v['value'], 2) if isinstance(v['value'], float) else v['value']
                else: continue
                stats.append(dict(stat=s.get('enum', '').title().replace('_', ' '), value=val, unit='%' if v.get('type') == 'PERCENTAGE' else ''))
    specs = [dict(name=s.get('name'), points=s.get('spentPoints'), active=s.get('active', False),
                  talents=[dict(name=t.get('name'), rank=t.get('rank'), text=t.get('description', '')) for t in s.get('talents') or []]) for s in c.get('specs') or []]
    return dict(key=k, name=c.get('name'), level=c.get('level'), race=(c.get('race') or {}).get('name'), cls=(c.get('class') or {}).get('name'),
                spec=max(specs, key=lambda s: s['points'] or 0)['name'] if specs else '', source='Armory',
                armoryUpdated=(c.get('lastUpdatedTimestamp') or {}).get('iso8601'), fetched=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
                url=URL.format(CHARS[k]), slots=slots, stats=stats, specs=specs)

def main():
    os.makedirs(os.path.join(OUT, 'raw'), exist_ok=True)
    data = {}
    for k, slug in CHARS.items():
        try: data[k] = plain(slug)
        except Exception as e: print(k, 'plain download failed:', e); data[k] = None
        print(k, 'from page HTML:', 'yes' if data[k] else 'no')
    missing = {k: s for k, s in CHARS.items() if not data[k]}
    if missing:
        for k, v in browser(missing).items():
            data[k] = v; print(k, 'from browser:', 'yes' if v else 'no')
    ok = 0
    norm = {k: normalise(k, raw) for k, raw in data.items() if raw}
    for k, q in list(QUEUE.items()):
        if k not in norm: continue
        for run in q.get('runs', []):
            d = os.path.join(RUNS, run); os.makedirs(d, exist_ok=True)
            snap = dict(fetched=norm[k]['fetched'], players={k: norm[k]})
            if q.get('me') in norm: snap['players'][q['me']] = norm[q['me']]
            json.dump(snap, open(os.path.join(d, 'gear_snapshot.json'), 'w'), indent=1)
            print(k, 'snapshot written to', run)
        del QUEUE[k]
    if os.path.exists(_o): json.dump(QUEUE, open(_o, 'w'), indent=1)
    for k, raw in data.items():
        if not raw or k not in ('haller', 'aeneran', 'moray'): continue  # others only go into run snapshots
        json.dump(raw, open(os.path.join(OUT, 'raw', k + '.json'), 'w'), indent=1)
        g = normalise(k, raw)
        old = os.path.join(OUT, k + '.json')
        if os.path.exists(old):
            prev = json.load(open(old))
            if 'role' in prev: g['role'] = prev['role']
            if {x: y for x, y in prev.items() if x != 'fetched'} == {x: y for x, y in g.items() if x != 'fetched'}: g['fetched'] = prev.get('fetched', g['fetched'])
        json.dump(g, open(old, 'w'), indent=1); ok += 1
        print(k, 'items:', len(g['slots']), 'level:', g['level'])
    if not ok: sys.exit('No armory data read for any character.')

if __name__ == '__main__':
    main()
