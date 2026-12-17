# "Compared to the other hunter" for Moray: only for runs with another hunter in the group (any player besides her who
# casts Auto Shot). Measures both the same way from the one log: damage by ability (pets kept separate), casts per minute,
# average hit and crit, attack power and max mana from the log's own unit info, time in melee range, how soon they open
# on a pull, and mana spent. Gear and talents come from data/gear/<name>.json if the armory job has read them.
# Usage: python3 scripts/hunter/build_hunter_compare.py logs/<log>.txt data/runs/<id>/moray   -> hunter_compare.json
import csv, io, json, os, sys, bisect, math, collections, statistics
from datetime import datetime

LOG, D = sys.argv[1], sys.argv[2]
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
def ts(s): return datetime.strptime(s.split('-')[0].strip(), '%m/%d/%Y %H:%M:%S.%f').timestamp()
DMG = ('SWING_DAMAGE', 'SPELL_DAMAGE', 'SPELL_PERIODIC_DAMAGE', 'RANGE_DAMAGE')
def queue_snapshot(full_name, me, run_dir):
    # ask the armory job to read this player once, close to the run (see fetch_armory.py), unless already done
    if os.path.exists(os.path.join(run_dir, 'gear_snapshot.json')): return
    q_path = os.path.join(ROOT, 'data', 'gear', 'others.json'); Q = json.load(open(q_path)) if os.path.exists(q_path) else {}
    Q = {k: v for k, v in Q.items() if isinstance(v, dict)}
    key = full_name.split('-')[0].lower(); run = os.path.relpath(os.path.abspath(run_dir), os.path.join(ROOT, 'data', 'runs'))
    e = Q.setdefault(key, dict(slug='-'.join(full_name.split('-')[:2]).lower(), runs=[], me=me))
    if run not in e['runs']: e['runs'].append(run)
    json.dump(Q, open(q_path, 'w'), indent=1); print('queued armory snapshot of', key, 'for', run)

ev = []
for line in open(LOG, encoding='utf-8', errors='ignore'):
    if '  ' not in line: continue
    a, b = line.rstrip('\n').split('  ', 1)
    try: ev.append((ts(a), next(csv.reader(io.StringIO(b)))))
    except Exception: pass
names = {}
for t, r in ev:
    if r[0] == 'SPELL_CAST_SUCCESS' and len(r) > 10 and r[10] == 'Auto Shot' and r[1].startswith('Player'): names[r[1]] = r[2].split('-')[0]
ME = next((g for g, n in names.items() if n == 'Moray'), None)
others = [g for g in names if g != ME]
out_path = os.path.join(D, 'hunter_compare.json')
if not ME or not others:
    if os.path.exists(out_path): os.remove(out_path)
    print('no other hunter in this run'); sys.exit(0)
OTHER = max(others, key=lambda g: sum(1 for t, r in ev if r[1:2] == [g]))
P = (lambda d: d['rows'])(json.load(open(os.path.join(D, 'pulls.json'))))
combat = sum(p['dur_s'] for p in P)
# pull windows (absolute), from the same split as the run's other data
HITS = (lambda d: d['rows'])(json.load(open(os.path.join(D, 'aen_hits.json'))))
fh = next(((t, r) for t, r in ev if r[1:2] == [ME] and r[0] in DMG and len(r) > 5 and r[5].startswith('Creature')), None)
h0 = min(HITS, key=lambda h: (h['pull'], h['t']))
T0 = fh[0] - next(p['start_s'] for p in P if p['n'] == h0['pull']) - h0['t']
PW = [(T0 + p['start_s'], T0 + p['start_s'] + p['dur_s']) for p in P]
owner = {}
for t, r in ev:
    s = 9 if r[0].startswith('SWING_') else 12 if r[0].startswith(('SPELL_', 'RANGE_')) else None
    if s and len(r) > s + 1 and r[s].startswith(('Pet-', 'Creature-')) and r[s + 1] in (ME, OTHER): owner[r[s]] = r[s + 1]
    if r[0] == 'SPELL_SUMMON' and r[1] in (ME, OTHER): owner[r[5]] = r[1]
pos = collections.defaultdict(list)
for t, r in ev:
    s = 9 if r[0].startswith('SWING_') else 12 if r[0].startswith(('SPELL_', 'RANGE_')) else None
    if s and len(r) > s + 17 and r[s] not in ('0000000000000000', ''):
        try: pos[r[s]].append((t, float(r[s + 14]), float(r[s + 15])))
        except ValueError: pass
for g in pos: pos[g].sort()
def near(g, t, w=1.5):
    L = pos.get(g)
    if not L: return None
    k = bisect.bisect_left(L, (t,)); best = None
    for j in (k - 1, k):
        if 0 <= j < len(L) and abs(L[j][0] - t) <= w and (best is None or abs(L[j][0] - t) < abs(best[0] - t)): best = L[j]
    return best
sw = collections.Counter(r[5] for t, r in ev if r[0] in ('SWING_DAMAGE', 'SWING_MISSED') and len(r) > 6 and r[1].startswith('Creature') and r[5].startswith('Player'))
TANK = sw.most_common(1)[0][0]
tank_first = []
for a, b in PW:
    x = next((t for t, r in ev if a - 3 <= t <= b and len(r) > 6 and r[1] == TANK and r[5].startswith('Creature') and (r[0] in DMG or r[0] in ('SWING_MISSED', 'SPELL_CAST_SUCCESS'))), None)
    tank_first.append(x)
def who(g):
    dmg, n, crit, hitsum, casts, pet = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    ap, maxm, spent, cost = [], 0, 0, collections.Counter()
    tgt = []
    for t, r in ev:
        if len(r) < 7: continue
        s = 9 if r[0].startswith('SWING') else 12
        if r[0] in DMG and r[5].startswith('Creature'):
            try: amt = int(r[s + 19])
            except (ValueError, IndexError): continue
            sp = 'Melee' if r[0] == 'SWING_DAMAGE' else r[10]
            if r[1] == g:
                dmg[sp] += amt; n[sp] += 1
                if len(r) > s + 26 and r[s + 26] == '1': crit[sp] += 1
            elif owner.get(r[1]) == g: pet[r[2]] += amt
        if r[1] == g and r[5].startswith('Creature') and (r[0] in DMG or r[0] == 'SPELL_CAST_SUCCESS'): tgt.append((t, r[5]))
        if r[1] == g and r[0] == 'SPELL_CAST_SUCCESS':
            casts[r[10]] += 1
            if len(r) > 25 and r[12] == g:
                try:
                    ap.append(int(r[16])); maxm = max(maxm, int(r[24]))
                    c = int(r[25]) if r[25].lstrip('-').isdigit() else 0; spent += max(0, c); cost[r[10]] += max(0, c)
                except ValueError: pass
    # time in melee range of current target, and how soon after the tank they first hit something in a pull
    tgt.sort(); melee = rng = 0
    for a, b in PW:
        tt = a
        while tt <= b:
            k = bisect.bisect_right(tgt, (tt, '~')) - 1
            if k >= 0 and tt - tgt[k][0] < 4:
                p, q = near(g, tt), near(tgt[k][1], tt)
                if p and q:
                    d = math.hypot(p[1] - q[1], p[2] - q[2])
                    if d < 5: melee += 1
                    elif d >= 8: rng += 1
            tt += 1
    opens = []
    for (a, b), tf in zip(PW, tank_first):
        x = next((t for t, r in ev if a - 3 <= t <= b and r[1:2] == [g] and r[0] in DMG and len(r) > 5 and r[5].startswith('Creature')), None)
        if x and tf: opens.append(x - tf)
    tot = sum(dmg.values())
    rows = [dict(spell=k, damage=v, hits=n[k], avg=round(v / max(n[k], 1)), crit=round(100 * crit[k] / max(n[k], 1), 1), casts=casts.get(k, 0)) for k, v in dmg.most_common()]
    return dict(damage=tot, dps=round(tot / combat, 1), pet=sum(pet.values()), pet_dps=round(sum(pet.values()) / combat, 1), pets=[dict(name=k, damage=v) for k, v in pet.most_common()],
                abilities=rows, casts=dict(casts.most_common()), cast_per_min={k: round(60 * v / combat, 1) for k, v in casts.items()},
                attack_power=round(statistics.median(ap)) if ap else None, max_mana=maxm, mana_spent=spent, mana_by_spell=dict(cost.most_common(8)),
                melee_pct=round(100 * melee / max(melee + rng, 1), 1), open_delay=round(statistics.median(opens), 1) if opens else None)
A, B = who(ME), who(OTHER)
oname = names[OTHER]
gear = lambda k: (json.load(open(os.path.join(ROOT, 'data', 'gear', k + '.json'))) if os.path.exists(os.path.join(ROOT, 'data', 'gear', k + '.json')) else None)
def gsum(g):
    if not g: return None
    return dict(level=g.get('level'), race=g.get('race'), role=g.get('role') or g.get('spec'), specs=[dict(name=s.get('name'), points=s.get('spentPoints'), talents=[t.get('name') + (f" {t.get('rank')}" if t.get('rank') else '') for t in s.get('talents', [])]) for s in (g.get('talents') or g.get('specs') or [])],
                slots=[dict(slot=s.get('slot'), item=s.get('item'), quality=s.get('quality'), stats=s.get('stats')) for s in g.get('slots', [])], stats=g.get('stats'))
# plain-language findings, ordered by how much damage they explain
F = []
F.append(dict(k='pet', size=B['pet'] - A['pet'], text=f"Pets: {oname}'s pets did {B['pet']:,} ({B['pet_dps']} a second). Without them the two of you were {'even' if abs(B['damage'] - A['damage']) < 0.05 * A['damage'] else ('ahead: ' + oname if B['damage'] > A['damage'] else 'ahead: Moray')}: {A['damage']:,} for Moray against {B['damage']:,} for {oname}."))
ss_a, ss_b = next((x for x in A['abilities'] if x['spell'] == 'Serpent Sting'), {'damage': 0}), next((x for x in B['abilities'] if x['spell'] == 'Serpent Sting'), {'damage': 0})
F.append(dict(k='sting', size=ss_b['damage'] - ss_a['damage'], text=f"Serpent Sting: {oname} cast it {B['casts'].get('Serpent Sting', 0)} times for {ss_b['damage']:,} ({round(100 * ss_b['damage'] / max(B['damage'], 1))}% of his own damage); Moray {A['casts'].get('Serpent Sting', 0)} times for {ss_a['damage']:,}."))
as_a, as_b = next((x for x in A['abilities'] if x['spell'] == 'Auto Shot'), {'damage': 0, 'hits': 0, 'avg': 0, 'crit': 0}), next((x for x in B['abilities'] if x['spell'] == 'Auto Shot'), {'damage': 0, 'hits': 0, 'avg': 0, 'crit': 0})
F.append(dict(k='auto', size=as_b['damage'] - as_a['damage'], text=f"Auto Shot: {oname} landed {as_b['hits']} shots to Moray's {as_a['hits']} (about {round(as_b['avg'])} against {round(as_a['avg'])} a hit, {as_b['crit']}% against {as_a['crit']}% crit). Time standing in melee range: {B['melee_pct']}% for {oname}, {A['melee_pct']}% for Moray."))
hm_a, hm_b = A['casts'].get("Hunter's Mark", 0), B['casts'].get("Hunter's Mark", 0)
F.append(dict(k='mark', size=A['mana_by_spell'].get("Hunter's Mark", 0), text=f"Hunter's Mark: Moray cast it {hm_a} times ({A['mana_by_spell'].get("Hunter's Mark", 0):,} mana); {oname} {hm_b}. With two hunters only one Mark counts on a mob, so that mana could have gone on shots."))
shots = ['Arcane Shot', 'Aimed Shot', 'Multi-Shot']
sa = sum(next((x['damage'] for x in A['abilities'] if x['spell'] == s), 0) for s in shots); sb = sum(next((x['damage'] for x in B['abilities'] if x['spell'] == s), 0) for s in shots)
F.append(dict(k='shots', size=sa - sb, text=f"Arcane, Aimed and Multi-Shot: Moray {sa:,} against {oname}'s {sb:,}. These are where her Marksmanship talents pay off; with more of them (Multi-Shot on packs especially) she pulls ahead."))
F.append(dict(k='mana', size=0, text=f"Mana: {oname} has a bigger bar ({B['max_mana']:,} against {A['max_mana']:,}) and spent {B['mana_spent']:,} to Moray's {A['mana_spent']:,}. Attack power from the log: {B['attack_power']} against {A['attack_power']}."))
gm, go = gear('moray'), gear(oname.lower())
if gm and go and gm.get('level') and go.get('level'):
    F.append(dict(k='level', size=0, text=f"Level and talents (armory today, may differ a little from the day of the run): Moray {gm['level']} {gm.get('spec') or ''}, {oname} {go['level']} {go.get('spec') or ''}. Same ranged weapon ({next((x['item'] for x in go['slots'] if x.get('slot') == 'Ranged'), '?')})" + (" as Moray." if next((x['item'] for x in go['slots'] if x.get('slot') == 'Ranged'), 1) == next((x['item'] for x in gm['slots'] if x.get('slot') == 'Ranged'), 2) else ".")))
F.sort(key=lambda f: -abs(f['size']))
# How close could she get? From this run's own Improvements estimates (ex_meta) and her gear plan's own estimate.
outlook = None
try:
    em = {r['imp']: r for r in json.load(open(os.path.join(D, 'ex_meta.json')))['rows']}
    habits = [(k, em[k]['title'], em[k]['run_gain']) for k in ('aoe', 'autoshot', 'backup', 'sting', 'drink', 'immune') if k in em and em[k]['run_gain'] > 0]
    mark_mana = A['mana_by_spell'].get("Hunter's Mark", 0)
    arc = next((x['avg'] for x in A['abilities'] if x['spell'] == 'Arcane Shot'), 0)
    mark_gain = round(mark_mana / 94 * arc) if mark_mana and arc else 0
    if mark_gain: habits.append(('mark', "Hunter's Mark mana on Arcane Shots instead", mark_gain))
    ceiling = sum(g for _, _, g in habits)
    plan = json.load(open(os.path.join(ROOT, 'data', 'plans', 'moray.json')))['plans'][0] if os.path.exists(os.path.join(ROOT, 'data', 'plans', 'moray.json')) else None
    import re as _re
    gp = None
    if plan:
        m = _re.search(r'about \+?(\d+(?:\.\d+)?)% damage', plan.get('summary', ''))
        gp = float(m.group(1)) if m else (sum((x.get('gain_pct') or 0) for x in plan['slots'].values() if isinstance(x, dict)) or None)
    real = A['damage'] + round(ceiling / 2)
    outlook = dict(actual=A['damage'], other_total=B['damage'] + B['pet'], other_alone=B['damage'], habits=[dict(k=k, title=t, gain=g) for k, t, g in sorted(habits, key=lambda x: -x[2])],
                   realistic=real, ceiling=A['damage'] + ceiling, gear_pct=gp, with_gear=round(real * (1 + gp / 100)) if gp else None, gear_label=(plan or {}).get('label', 'Next Gear'))
except Exception as e:
    print('outlook skipped:', e)
out = dict(outlook=outlook, other=oname, me='Moray', tank=names.get(TANK, ''), combat_s=combat, moray=A, other_stats=B, findings=F, gear=dict(moray=gsum(gear('moray')), other=gsum(gear(oname.lower()))))
json.dump(out, open(out_path, 'w'), indent=1)
print('compared with', oname, '| Moray', A['damage'], oname, B['damage'], '+pet', B['pet'])
for f in F: print('  ', f['k'], f['size'], '|', f['text'][:150])
queue_snapshot(next(r[2] for t, r in ev if r[1:2] == [OTHER]), 'moray', D)
