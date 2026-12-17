# Add one run to the site: every builder in order, then the run's entry at the top of data/runs.json.
# Usage:
#   python3 scripts/add_run.py --id 2026-12-16-1445-sm-gy --log logs/WoWCombatLog-121626_144529.txt \
#     --label "Dec 16, afternoon (2:45 pm)" --dungeon "Scarlet Monastery: Graveyard" \
#     --tank Malisfleure-Duparterre-Normal-US --other Angelic-Morningstar-Normal-US \
#     --group "Malisfleure (warrior tank),Angelic (shadow priest),Haller (healer),Aeneran (shadow priest),Moray (hunter)" \
#     [--chars haller,aeneran,moray] [--healer Kitten-Foreman-Normal-US]
# --other is the fifth player (the builders call that slot 'Ret'). --healer only when someone else healed.
import argparse, json, os, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
ap = argparse.ArgumentParser()
for a in ('id', 'log', 'label', 'dungeon', 'tank', 'other', 'group'): ap.add_argument('--' + a, required=True)
ap.add_argument('--chars', default='haller,aeneran,moray'); ap.add_argument('--healer', default=None)
A = ap.parse_args()
chars = A.chars.split(','); run = os.path.join('data', 'runs', A.id)
party = {'Tank': A.tank, 'Ret': A.other}
if A.healer: party['Haller'] = A.healer
env = dict(os.environ, VALK_PARTY=json.dumps(party))
def sh(*cmd):
    print('$', ' '.join(cmd)); r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    if r.returncode: print(r.stdout[-2000:], r.stderr[-3000:]); sys.exit(f'failed: {cmd[1]}')
    return r.stdout
py = sys.executable
for c in chars: os.makedirs(os.path.join(ROOT, run, c), exist_ok=True)
if 'haller' in chars: sh(py, 'scripts/build_haller.py', A.log, f'{run}/haller')
if 'aeneran' in chars:
    sh(py, 'scripts/build_examples.py', A.log, f'{run}/aeneran'); sh(py, 'scripts/build_aggro.py', A.log, f'{run}/aeneran')
    sh(py, 'scripts/build_priest_compare.py', A.log, f'{run}/aeneran')
if 'moray' in chars:
    sh(py, 'scripts/hunter/build_hunter_examples.py', A.log, f'{run}/moray'); sh(py, 'scripts/hunter/build_aggro.py', A.log, f'{run}/moray')
    D = os.path.join(ROOT, run, 'moray')
    for f in ('details', 'mana'):  # the hunter scripts reuse the shadow priest's names
        p = os.path.join(D, f + '.json'); d = json.load(open(p))
        for r in d['rows']:
            if r.get('who') == 'Aeneran': r['who'] = 'Moray'
            if 'aeneran' in r: r['moray'] = r.pop('aeneran')
        json.dump(d, open(p, 'w'))
    try: os.remove(os.path.join(D, 'aen_spans.json'))
    except FileNotFoundError: pass
    sh(py, 'scripts/hunter/build_moray_more.py', A.log, f'{run}/moray'); sh(py, 'scripts/hunter/build_hunter_compare.py', A.log, f'{run}/moray')
if 'zadkiel' in chars: sh(py, 'scripts/tank/build_tank.py', A.log, f'{run}/zadkiel')
sh(py, 'scripts/summarize_run.py', run, A.log)
if 'zadkiel' in chars: sh(py, 'scripts/tank/build_tank.py', A.log, f'{run}/zadkiel')  # its summary block, after summarize
sh(py, 'scripts/build_party.py', A.log, run)
S = json.load(open(os.path.join(ROOT, run, 'summary.json'))); PV = json.load(open(os.path.join(ROOT, run, 'party_view.json')))
first = next(c for c in chars if c in S)
pulls = json.load(open(os.path.join(ROOT, run, {'haller': 'haller/h_pulls.json'}.get(first, f'{first}/pulls.json'))))['rows']
R = json.load(open(os.path.join(ROOT, 'data', 'runs.json')))
R = [r for r in R if r['id'] != A.id]
e = dict(id=A.id, date=A.id[:10], label=A.label, dungeon=A.dungeon, log=A.log, group=[g.strip() for g in A.group.split(',')], chars=chars,
         pulls=len(pulls), minutes=round(PV['combat_min']))
for c, k in (('haller', 'healing'), ('aeneran', 'damage'), ('moray', 'damage')):
    if c in S: e[f'{c}_{k}'] = S[c][k]
if 'zadkiel' in S: e['zadkiel_taken'] = S['zadkiel']['taken']
R.insert(0, e)  # newest first: add runs oldest to newest
json.dump(R, open(os.path.join(ROOT, 'data', 'runs.json'), 'w'), indent=1)
print('added', A.id, {k: e[k] for k in e if k.endswith(('healing', 'damage', 'taken')) or k in ('pulls', 'minutes')})
