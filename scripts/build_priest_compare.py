# "Compared to the other shadow priest" for Aeneran: only for runs with another damage priest in the group (any player
# besides him who casts Mind Flay). Measures both the same way from the one log: damage by ability, casts per minute,
# average hit and crit, Shadow Word: Pain upkeep and ticks per cast, wand share, mana (max, spent, damage per mana,
# time near empty), how soon they open after the tank, and hits taken from mobs. Gear is read by the page from
# data/gear/<name>.json once the armory job has fetched it (data/gear/others.json lists the other players).
# Usage: python3 scripts/build_priest_compare.py logs/<log>.txt data/runs/<id>/aeneran   -> priest_compare.json
import csv, io, json, os, sys, bisect, collections, statistics
from datetime import datetime

LOG, D = sys.argv[1], sys.argv[2]
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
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
    if r[0] == 'SPELL_CAST_SUCCESS' and len(r) > 10 and r[10] == 'Mind Flay' and r[1].startswith('Player'): names[r[1]] = r[2].split('-')[0]
ME = next((g for g, n in names.items() if n == 'Aeneran'), None)
others = [g for g in names if g != ME]
out_path = os.path.join(D, 'priest_compare.json')
if not ME or not others:
    if os.path.exists(out_path): os.remove(out_path)
    print('no other shadow priest in this run'); sys.exit(0)
OTHER = max(others, key=lambda g: sum(1 for t, r in ev if r[1:2] == [g]))
oname = names[OTHER]
P = json.load(open(os.path.join(D, 'pulls.json')))['rows']
combat = sum(p['dur_s'] for p in P)
# pull windows (absolute), aligned to the run's own pull split through his first hit
HITS = json.load(open(os.path.join(D, 'aen_hits.json')))['rows']
fh = next(((t, r) for t, r in ev if r[1:2] == [ME] and r[0] in DMG and len(r) > 5 and r[5].startswith('Creature')), None)
h0 = min(HITS, key=lambda h: (h['pull'], h['t']))
T0 = fh[0] - next(p['start_s'] for p in P if p['n'] == h0['pull']) - h0['t']
PW = [(T0 + p['start_s'], T0 + p['start_s'] + p['dur_s']) for p in P]
starts = [a for a, b in PW]
def in_pull(t):
    k = bisect.bisect_right(starts, t) - 1
    return k >= 0 and t <= PW[k][1] + 1
sw = collections.Counter(r[5] for t, r in ev if r[0] in ('SWING_DAMAGE', 'SWING_MISSED') and len(r) > 6 and r[1].startswith('Creature') and r[5].startswith('Player'))
TANK = sw.most_common(1)[0][0]
tank_first = [next((t for t, r in ev if a - 3 <= t <= b and len(r) > 6 and r[1] == TANK and r[5].startswith('Creature') and (r[0] in DMG or r[0] in ('SWING_MISSED', 'SPELL_CAST_SUCCESS'))), None) for a, b in PW]
died = {}
for t, r in ev:
    if r[0] == 'UNIT_DIED' and len(r) > 5 and r[5].startswith('Creature'): died.setdefault(r[5], t)
mob_seen = set(r[5] for t, r in ev if r[0] in DMG and len(r) > 5 and r[5].startswith('Creature') and r[1].startswith('Player') and in_pull(t))
# spell ids -> rank, for the spells whose ranks matter at these levels (Classic ids, used by Forever)
RANK = {589: 1, 594: 2, 970: 3, 992: 4, 2767: 5, 10892: 6, 8092: 1, 8102: 2, 8103: 3, 8104: 4, 8105: 5, 8106: 6}
RANK = {str(k): v for k, v in RANK.items()}
RANK_LVL = {'Shadow Word: Pain': {4: 26, 5: 34, 6: 42}, 'Mind Blast': {4: 28, 5: 34, 6: 40}}
def who(g):
    dmg, n, crit, casts, cost = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    maxm, spent, mana, taken, hits_taken, deaths = 0, 0, [], 0, 0, 0
    swp_apps, swp_ticks, swp_mobs = 0, 0, set(); ids = collections.defaultdict(collections.Counter)
    for t, r in ev:
        if len(r) < 7: continue
        e = r[0]; s = 9 if e.startswith('SWING') else 12
        if e in DMG and r[1] == g and r[5].startswith('Creature'):
            try: amt = int(r[s + 19])
            except (ValueError, IndexError): continue
            sp = 'Wand' if r[10:11] == ['Shoot'] else ('Melee' if e == 'SWING_DAMAGE' else r[10])
            dmg[sp] += amt; n[sp] += 1
            if len(r) > s + 26 and r[s + 26] == '1': crit[sp] += 1
            if sp == 'Shadow Word: Pain': swp_ticks += 1
        if e in DMG and r[5] == g and r[1].startswith('Creature'):
            try: taken += int(r[s + 19]); hits_taken += 1
            except (ValueError, IndexError): pass
        if e == 'UNIT_DIED' and r[5] == g: deaths += 1
        if r[1] == g and e in ('SPELL_AURA_APPLIED', 'SPELL_AURA_REFRESH') and r[10] == 'Shadow Word: Pain': swp_apps += 1; swp_mobs.add(r[5])
        if r[1] == g and e == 'SPELL_CAST_SUCCESS':
            sp = 'Wand' if r[10] == 'Shoot' else r[10]; casts[sp] += 1; ids[sp][r[9]] += 1
            if len(r) > 25 and r[12] == g:
                try:
                    maxm = max(maxm, int(r[24])); c = int(r[25]) if r[25].lstrip('-').isdigit() else 0
                    spent += max(0, c); cost[sp] += max(0, c)
                except ValueError: pass
        # mana samples from any event that carries his own unit info
        if len(r) > s + 12 and r[s] == g and in_pull(t):
            try:
                pw_, mx = int(r[s + 11]), int(r[s + 12])
                if mx > 0: mana.append((t, pw_ / mx))
            except ValueError: pass
    # seconds of fighting near empty: sample once a second inside pulls
    mana.sort(); low = tot = 0
    for a, b in PW:
        tt = a
        while tt <= b:
            k = bisect.bisect_right(mana, (tt, 9)) - 1
            if k >= 0 and tt - mana[k][0] < 6:
                tot += 1; low += mana[k][1] < 0.1
            tt += 1
    pull_start = []
    for a, b in PW:
        k = bisect.bisect_left(mana, (a, -1))
        if k < len(mana) and mana[k][0] <= a + 5: pull_start.append(mana[k][1])
    opens = []
    for (a, b), tf in zip(PW, tank_first):
        x = next((t for t, r in ev if a - 3 <= t <= b and r[1:2] == [g] and r[0] in DMG and len(r) > 5 and r[5].startswith('Creature')), None)
        if x and tf: opens.append(x - tf)
    total = sum(dmg.values()); spell = total - dmg['Wand'] - dmg['Melee']
    rows = [dict(spell=k, damage=v, hits=n[k], avg=round(v / max(n[k], 1)), crit=round(100 * crit[k] / max(n[k], 1), 1), casts=casts.get(k, 0), mana=cost.get(k, 0)) for k, v in dmg.most_common()]
    return dict(damage=total, dps=round(total / combat, 1), abilities=rows, casts=dict(casts.most_common()), cast_per_min={k: round(60 * v / combat, 1) for k, v in casts.items()},
                max_mana=maxm, mana_spent=spent, mana_by_spell=dict(cost.most_common(8)), dmg_per_mana=round(spell / max(spent, 1), 2),
                wand_pct=round(100 * dmg['Wand'] / max(total, 1), 1), low_mana_pct=round(100 * low / max(tot, 1), 1),
                start_mana_pct=round(100 * statistics.median(pull_start)) if pull_start else None,
                swp_casts=swp_apps, swp_ticks_per=round(swp_ticks / max(swp_apps, 1), 1), swp_cover=round(100 * len(swp_mobs & mob_seen) / max(len(mob_seen), 1), 1),
                ranks={k: RANK.get(v.most_common(1)[0][0]) for k, v in ids.items() if RANK.get(v.most_common(1)[0][0])},
                open_delay=round(statistics.median(opens), 1) if opens else None, taken=taken, hits_taken=hits_taken, deaths=deaths)
A, B = who(ME), who(OTHER)
ab = lambda S, k: next((x for x in S['abilities'] if x['spell'] == k), dict(damage=0, hits=0, avg=0, crit=0, casts=0, mana=0))
# plain-language findings, ordered by how much damage they explain
F = []
diff = B['damage'] - A['damage']
lead = 'even' if abs(diff) < 0.05 * max(A['damage'], 1) else (oname + ' ahead' if diff > 0 else 'Aeneran ahead')
for sp in ('Shadow Word: Pain', 'Mind Flay', 'Mind Blast', 'Shadow Word: Death', 'Devouring Plague', 'Wand'):
    a, b = ab(A, sp), ab(B, sp)
    if not (a['damage'] or b['damage']): continue
    extra = ''
    if sp == 'Shadow Word: Pain': extra = f" Pain on {A['swp_cover']}% / {B['swp_cover']}% of the mobs fought, {A['swp_ticks_per']} / {B['swp_ticks_per']} ticks per cast."
    if sp == 'Wand': extra = f" That's {A['wand_pct']}% of Aeneran's damage and {B['wand_pct']}% of {oname}'s."
    if sp == 'Mind Blast' and a['mana'] and ab(A, 'Mind Flay')['mana']:
        extra = f" Per mana, Mind Blast gave Aeneran {round(a['damage'] / a['mana'], 1)} damage against Mind Flay's {round(ab(A, 'Mind Flay')['damage'] / ab(A, 'Mind Flay')['mana'], 1)}: {a['mana']:,} mana went on Blasts, and he was near empty for {A['low_mana_pct']}% of the fighting against {B['low_mana_pct']}% for {oname}."
    F.append(dict(k=sp, size=b['damage'] - a['damage'], text=f"{sp}: Aeneran {a['damage']:,} from {a['casts'] or a['hits']} {'casts' if a['casts'] else 'hits'}, {oname} {b['damage']:,} from {b['casts'] or b['hits']}" + (f" (about {a['avg']} / {b['avg']} a hit)." if sp != 'Shadow Word: Pain' else '.') + extra))
F.append(dict(k='mana', size=0, text=f"Mana: bars of {A['max_mana']:,} / {B['max_mana']:,}; spent {A['mana_spent']:,} / {B['mana_spent']:,}, for {A['dmg_per_mana']} / {B['dmg_per_mana']} spell damage per mana. Near empty (under 10%) for {A['low_mana_pct']}% / {B['low_mana_pct']}% of the fighting."))
F.append(dict(k='aggro', size=0, text=f"Hits taken from mobs: {A['hits_taken']} for {A['taken']:,} on Aeneran, {B['hits_taken']} for {B['taken']:,} on {oname}." + (f" Deaths: {A['deaths']} / {B['deaths']}." if A['deaths'] or B['deaths'] else '')))
rank_gain, rank_bits = 0, []
for sp in ('Shadow Word: Pain', 'Mind Blast'):
    ra, rb = A['ranks'].get(sp), B['ranks'].get(sp)
    if ra and rb and rb > ra:
        a, b = ab(A, sp), ab(B, sp); g = round(a['hits'] * (b['avg'] - a['avg']))
        if g > 0: rank_gain += g; rank_bits.append(f"{sp} Rank {ra} against {oname}'s Rank {rb} (needs level {RANK_LVL[sp].get(rb, '?')}): about {a['avg']} a hit against {b['avg']}")
if rank_bits:
    F.append(dict(k='ranks', size=rank_gain, text='Spell ranks: Aeneran cast ' + '; '.join(rank_bits) + f". Over his casts that's up to about {rank_gain:,} damage. Higher ranks cost more mana, though, so with his mana running dry the real gain is smaller."))
F.sort(key=lambda f: -abs(f['size']))
# How close could he get? From this run's own Improvements estimates and his gear plan's own estimate.
outlook = None
try:
    em = {r['imp']: r for r in json.load(open(os.path.join(D, 'ex_meta.json')))['rows']}
    habits = []
    fl = max((em[k] for k in ('flay', 'spend') if k in em), key=lambda r: r['run_gain'], default=None)  # 'spend' includes 'flay'
    if fl and fl['run_gain'] > 0: habits.append((fl['imp'], fl['title'], fl['run_gain']))
    habits += [(k, em[k]['title'], em[k]['run_gain']) for k in ('plague', 'swp') if k in em and em[k]['run_gain'] > 0]
    if rank_gain: habits.append(('ranks', 'Rank 5 Pain and Mind Blast', rank_gain))
    ceiling = sum(g for _, _, g in habits)
    real = A['damage'] + round(ceiling / 2)
    pp = os.path.join(ROOT, 'data', 'plans', 'aeneran.json'); plan = json.load(open(pp))['plans'][0] if os.path.exists(pp) else None
    gp = (sum((x.get('gain_pct') or 0) for x in plan['slots'].values() if isinstance(x, dict)) or None) if plan else None
    outlook = dict(actual=A['damage'], other=B['damage'], habits=[dict(k=k, title=t, gain=g) for k, t, g in sorted(habits, key=lambda x: -x[2])], realistic=real,
                   gear_pct=gp, with_gear=round(real * (1 + gp / 100)) if gp else None, gear_label=(plan or {}).get('label', 'Next Gear'))
except Exception as e:
    print('outlook skipped:', e)
json.dump(dict(other=oname, other_key=oname.lower(), me='Aeneran', tank=next((r[6] for t, r in ev if r[5:6] == [TANK]), '').split('-')[0], combat_s=combat,
               aeneran=A, other_stats=B, findings=F, outlook=outlook), open(out_path, 'w'), indent=1)
print('compared with', oname, '| Aeneran', A['damage'], oname, B['damage'])
for f in F: print('  ', f['k'], f['size'], '|', f['text'][:170])
print({k: (A[k], B[k]) for k in ('dps', 'max_mana', 'mana_spent', 'dmg_per_mana', 'wand_pct', 'low_mana_pct', 'start_mana_pct', 'swp_cover', 'swp_ticks_per', 'open_delay', 'hits_taken')})
print(outlook)
queue_snapshot(next(r[2] for t, r in ev if r[1:2] == [OTHER]), 'aeneran', D)
