# Checks a gear-plan JSON file from another Claude and saves it as data/plans/<character>.json.
# Usage: python3 scripts/import_plan.py <file.json>
import json, sys, os, re
SLOTS = 'head neck shoulder back chest shirt tabard wrist hands waist legs feet f1 f2 t1 t2 main off ranged'.split()
CHARS = {'haller', 'aeneran', 'moray'}
d = json.load(open(sys.argv[1], encoding='utf-8'))
errs = []
if d.get('schema') != 'valkorion-gear-plan/1': errs.append('schema must be "valkorion-gear-plan/1"')
ch = str(d.get('character', '')).lower()
if ch not in CHARS: errs.append('character must be Haller, Aeneran or Moray')
if not isinstance(d.get('plans'), list) or not d['plans']: errs.append('plans must be a non-empty list')
for i, p in enumerate(d.get('plans') or []):
    if not re.fullmatch(r'[a-z0-9_-]+', str(p.get('id', ''))): errs.append(f'plan {i}: id must be lowercase letters, digits, - or _')
    if not p.get('label'): errs.append(f'plan {i}: label is missing')
    for k, s in (p.get('slots') or {}).items():
        if k not in SLOTS: errs.append(f'plan {p.get("id")}: unknown slot "{k}"')
        if not isinstance(s, dict) or 'item' not in s: errs.append(f'plan {p.get("id")}: slot {k} needs an "item"')
        elif s.get('quality') and s['quality'] not in ('poor', 'com', 'unc', 'rare', 'epic'): errs.append(f'plan {p.get("id")}: slot {k} quality "{s["quality"]}"')
warn = []
for p in (d.get('plans') or [])[:1]:
    for k, s in (p.get('slots') or {}).items():
        if isinstance(s, dict) and s.get('item') and 'gain_pct' not in s: warn.append(f'{p.get("label")}: {k} ({s["item"]}) has no gain_pct')
        elif isinstance(s, dict) and 'gain_pct' in s and not isinstance(s['gain_pct'], (int, float)): errs.append(f'{p.get("label")}: {k} gain_pct must be a number')
if errs:
    print('Not imported:'); [print(' -', e) for e in errs]; sys.exit(1)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'plans', ch + '.json')
json.dump(d, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
[print('Note:', w) for w in warn]
print(f'Saved {ch}: ' + ', '.join(f'{p["label"]} ({len(p.get("slots") or {})} slots)' for p in d['plans']))
