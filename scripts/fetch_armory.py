# Reads each character's WoW Forever armory page and writes data/gear/<name>.json (gear, stats, talents),
# plus the raw page data in data/gear/raw/<name>.json so the format can be checked.
# The armory puts its data in window.characterProfileInitialState. A plain download is tried first;
# if the data isn't in the page's HTML, a headless Chromium (Playwright) loads the page and reads it.
# Run by .github/workflows/armory.yml on a schedule; can also be run by hand: python3 scripts/fetch_armory.py
import json, os, re, sys, urllib.request, datetime

CHARS = {'haller': 'haller-valkorion', 'aeneran': 'aeneran-valkorion', 'moray': 'moray-valkorion'}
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

def text(v):
    if isinstance(v, dict): return v.get('display_string') or v.get('name') or v.get('value') or v.get('type') or ''
    return '' if v is None else str(v)

def find(o, key):
    # first value for key anywhere in nested data
    if isinstance(o, dict):
        if key in o: return o[key]
        for v in o.values():
            r = find(v, key)
            if r is not None: return r
    elif isinstance(o, list):
        for v in o:
            r = find(v, key)
            if r is not None: return r
    return None

def normalise(k, raw):
    ch = find(raw, 'character') or raw
    out = dict(key=k, name=text(ch.get('name')) if isinstance(ch, dict) else k, fetched=datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'),
               source='Armory', level=find(ch, 'level'), race=text(find(ch, 'race')), cls=text(find(ch, 'class')),
               spec=text(find(ch, 'spec') or find(ch, 'activeSpec')), ilvl=find(ch, 'averageItemLevel') or find(ch, 'equippedItemLevel'))
    items = find(raw, 'equipment') or find(raw, 'items') or []
    if isinstance(items, dict): items = items.get('items') or list(items.values())
    slots = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict): continue
        stats = it.get('stats') or []
        lines = [text(s) for s in stats] if isinstance(stats, list) else []
        for extra in ('weapon', 'armor', 'spells', 'enchantments', 'set'):
            v = it.get(extra)
            if isinstance(v, dict): lines.append(text(v.get('display_string') or v.get('damage') or v.get('name') or ''))
            elif isinstance(v, list): lines += [text(x) for x in v]
        slots.append(dict(slot=text(it.get('slot') or it.get('inventoryType') or it.get('slotName')), item=text(it.get('name')),
                          quality=text(it.get('quality')).lower()[:4], stats=', '.join(x for x in lines if x), id=(it.get('item') or {}).get('id') if isinstance(it.get('item'), dict) else it.get('id')))
    out['slots'] = slots
    st = find(raw, 'statistics') or find(raw, 'stats')
    out['stats'] = st if isinstance(st, (dict, list)) else None
    out['talents'] = find(raw, 'talents') or find(raw, 'specializations')
    return out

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
    for k, raw in data.items():
        if not raw: continue
        json.dump(raw, open(os.path.join(OUT, 'raw', k + '.json'), 'w'), indent=1)
        g = normalise(k, raw)
        old = os.path.join(OUT, k + '.json')
        if os.path.exists(old):
            prev = json.load(open(old))
            for f in ('role', 'note_manual'):
                if f in prev: g[f] = prev[f]
        json.dump(g, open(old, 'w'), indent=1); ok += 1
        print(k, 'items:', len(g['slots']), 'level:', g['level'])
    if not ok: sys.exit('No armory data read for any character.')

if __name__ == '__main__':
    main()
