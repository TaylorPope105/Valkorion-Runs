# Three more Improvements for Moray, each estimated per run from her own log (so they rank differently run to run):
#   backup  - Step back and shoot: stretches where she was in melee with a mob that was hitting someone else. Those seconds
#             are counted at her own ranged damage rate from this run (all shots, measured while she was 8+ yd out) instead of
#             her melee rate, after 1.5 s to step out. Mana: her measured spend rate at range.
#   aoe     - Multi-Shot on packs: each Aimed Shot cast while 3+ mobs had been on the tank 3+ s becomes a Multi-Shot (they share
#             a 6 s cooldown in Forever), worth her average Multi-Shot hit x up to 3 targets; plus times that shared cooldown sat
#             ready 2+ s on such a pack while she was 8+ yd out with 25%+ mana (one Multi-Shot each, 118 mana).
#   sting   - Stings on mobs about to die: a Serpent Sting on a mob that died within 6 s (one tick at most), cast while Arcane
#             Shot was ready, becomes an Arcane Shot (her average Arcane hit this run, +14 mana). Leaves out the Rapid
#             Recuperation mana a sting gives, so this is the damage side only.
# Usage: python3 scripts/hunter/build_moray_more.py logs/<log>.txt data/runs/<id>/moray
# Adds rows (imp = backup / aoe / sting) to ex_meta.json, ex_series.json and ex_casts.json, replacing earlier ones.
import csv, io, json, os, sys, bisect, math, collections
from datetime import datetime

LOG, D = sys.argv[1], sys.argv[2]
M = 'Player-6921-0261675D'
def ts(s): return datetime.strptime(s.split('-')[0].strip(), '%m/%d/%Y %H:%M:%S.%f').timestamp()
DMG = ('SWING_DAMAGE', 'SPELL_DAMAGE', 'SPELL_PERIODIC_DAMAGE', 'RANGE_DAMAGE'); MISS = ('SWING_MISSED', 'SPELL_MISSED', 'RANGE_MISSED', 'SPELL_PERIODIC_MISSED')
ev = []
for line in open(LOG, encoding='utf-8', errors='ignore'):
    if '  ' not in line: continue
    a, b = line.rstrip('\n').split('  ', 1)
    try: ev.append((ts(a), next(csv.reader(io.StringIO(b)))))
    except Exception: pass
rows = lambda f: (lambda d: d['rows'] if isinstance(d, dict) else d)(json.load(open(os.path.join(D, f))))
P = rows('pulls.json'); HITS = rows('aen_hits.json')
# pull clock: T0 so that abs time = T0 + start_s + t
first_hit = next(((t, r) for t, r in ev if r[1:2] == [M] and r[0] in DMG and len(r) > 5 and r[5].startswith('Creature')), None)
h0 = min(HITS, key=lambda h: (h['pull'], h['t']))
T0 = first_hit[0] - next(p['start_s'] for p in P if p['n'] == h0['pull']) - h0['t']
PW = [(p['n'], T0 + p['start_s'], T0 + p['start_s'] + p['dur_s']) for p in P]
def pull_of(t):
    for n, a, b in PW:
        if a - 0.5 <= t <= b + 0.5: return n
    return None
# positions and mana
pos, mana = collections.defaultdict(list), []
for t, r in ev:
    s = 9 if r[0].startswith('SWING_') else 12 if r[0].startswith(('SPELL_', 'RANGE_')) else None
    if s and len(r) > s+17 and r[s] not in ('0000000000000000', ''):
        try: pos[r[s]].append((t, float(r[s+14]), float(r[s+15])))
        except ValueError: pass
        if r[s] == M:
            try: mana.append((t, int(r[s+11]), int(r[s+12])))
            except ValueError: pass
for g in pos: pos[g].sort()
mana.sort()
MAXM = max((m[2] for m in mana), default=1140)
def mana_at(t):
    k = bisect.bisect_right(mana, (t, 1e9, 1e9)) - 1
    return mana[k][1] if k >= 0 else MAXM
def near(g, t, w=1.5):
    L = pos.get(g)
    if not L: return None
    k = bisect.bisect_left(L, (t,)); best = None
    for j in (k-1, k):
        if 0 <= j < len(L) and abs(L[j][0]-t) <= w and (best is None or abs(L[j][0]-t) < abs(best[0]-t)): best = L[j]
    return best
def dist(a, b, t):
    p, q = near(a, t), near(b, t)
    return math.hypot(p[1]-q[1], p[2]-q[2]) if p and q else None
# who each mob was hitting, her target over time, her damage and casts
hits_on = collections.defaultdict(list); her_tgt = []; her_dmg = []; casts = []
for t, r in ev:
    if len(r) < 7: continue
    if r[1].startswith('Creature') and r[5].startswith('Player') and (r[0] in DMG or r[0] in MISS): hits_on[r[1]].append((t, r[5]))
    if r[1] == M and r[5].startswith('Creature'):
        if r[0] in DMG + MISS or r[0] == 'SPELL_CAST_SUCCESS': her_tgt.append((t, r[5]))
        if r[0] in DMG:
            s = 9 if r[0].startswith('SWING') else 12
            try: amt = int(r[s+19])
            except (ValueError, IndexError): continue
            kind = 'melee' if r[0] == 'SWING_DAMAGE' or r[10] in ('Raptor Strike', 'Wing Clip', 'Mongoose Bite') else 'dot' if r[0] == 'SPELL_PERIODIC_DAMAGE' else 'ranged'
            her_dmg.append((t, amt, kind, r[10] if r[0] != 'SWING_DAMAGE' else 'Melee', r[5]))
    if r[1] == M and r[0] == 'SPELL_CAST_SUCCESS': casts.append((t, r[10], r[5]))
for g in hits_on: hits_on[g].sort()
her_tgt.sort()
def mob_on(g, t):
    L = hits_on.get(g, []); k = bisect.bisect_right(L, (t, '~')) - 1
    return L[k][1] if k >= 0 and t - L[k][0] < 4 else None
def target_at(t):
    k = bisect.bisect_right(her_tgt, (t, '~')) - 1
    return her_tgt[k][1] if k >= 0 and t - her_tgt[k][0] < 4 else None
# ---- rates: ranged damage per second while 8+ yd out; melee damage per second while in melee; mana spend at range
samples = []  # (t, pull, zone, target)
for n, a, b in PW:
    tt = a
    while tt <= b:
        g = target_at(tt); d = dist(M, g, tt) if g else None
        if d is not None: samples.append((tt, n, 'melee' if d < 5 else 'dead' if d < 8 else 'range', g))
        tt += 0.5
range_s = 0.5 * sum(1 for s in samples if s[2] == 'range'); melee_s = 0.5 * sum(1 for s in samples if s[2] == 'melee')
ST = [s[0] for s in samples]
def zone(t):
    k = bisect.bisect_left(ST, t)
    best = None
    for j in (k-1, k):
        if 0 <= j < len(ST) and abs(ST[j] - t) <= 0.5 and (best is None or abs(ST[j] - t) < abs(ST[best] - t)): best = j
    return samples[best][2] if best is not None else None
rng_dmg = sum(a for t, a, k, sp, g in her_dmg if k == 'ranged' and zone(t) == 'range')
mel_dmg = sum(a for t, a, k, sp, g in her_dmg if k == 'melee')
R_RANGE = rng_dmg / max(range_s, 1); R_MELEE = mel_dmg / max(melee_s, 1)
COST = {'Arcane Shot': 94, 'Multi-Shot': 118, 'Aimed Shot': 115, 'Serpent Sting': 80, "Hunter's Mark": 50, 'Concussive Shot': 50}
spend_range = sum(COST.get(sp, 0) for t, sp, g in casts if zone(t) == 'range') / max(range_s, 1)
# ---- backup episodes: melee stretches on mobs busy with someone else
ep = []; cur = None
for t, n, z, g in samples:
    ok = z == 'melee' and mob_on(g, t) not in (None, M)
    if ok and cur and t - cur['b'] <= 1.0 and cur['n'] == n: cur['b'] = t
    elif ok: cur = dict(n=n, a=t, b=t); ep.append(cur)
for e in ep:
    e['secs'] = e['b'] - e['a'] + 0.5
    e['gain'] = max(0.0, (R_RANGE - R_MELEE) * max(0.0, e['secs'] - 1.5))
    e['mana'] = spend_range * max(0.0, e['secs'] - 1.5)
# ---- aoe
first = {}; died = {}
for t, r in ev:
    if len(r) < 7: continue
    if r[0] == 'UNIT_DIED' and r[5].startswith('Creature'): died.setdefault(r[5], t)
    elif (r[0] in DMG or r[0] in MISS) and r[5].startswith('Creature') and r[1].startswith(('Player', 'Pet')): first.setdefault(r[5], t)
    elif (r[0] in DMG or r[0] in MISS) and r[1].startswith('Creature') and r[5].startswith('Player'): first.setdefault(r[1], t)
sw = collections.Counter(r[5] for t, r in ev if r[0] in ('SWING_DAMAGE', 'SWING_MISSED') and len(r) > 6 and r[1].startswith('Creature') and r[5].startswith('Player'))
TANK = sw.most_common(1)[0][0]; tank_first = {}
for t, r in ev:
    if len(r) > 6 and r[1] == TANK and r[5].startswith('Creature') and (r[0] in DMG or r[0] in MISS or r[0] in ('SPELL_CAST_SUCCESS', 'SPELL_AURA_APPLIED')): tank_first.setdefault(r[5], t)
alive = [(first[g], died.get(g, 1e18), g) for g in first]
def ready(t): return sum(1 for a, b, g in alive if a <= t < b and g in tank_first and t - tank_first[g] >= 3)
ms_hits = [a for t, a, k, sp, g in her_dmg if sp == 'Multi-Shot']
ms_casts = [c for c in casts if c[1] == 'Multi-Shot']
MS_HIT = sum(ms_hits) / max(len(ms_hits), 1) if ms_hits else 140
aimed = [c for c in casts if c[1] == 'Aimed Shot']
def aimed_dmg(t, g):
    return next((a for tt, a, k, sp, gg in her_dmg if sp == 'Aimed Shot' and gg == g and t <= tt <= t + 3), 0)
aoe_ev = []
for t, sp, g in aimed:
    k = ready(t)
    if k >= 3 and pull_of(t):
        new = MS_HIT * min(3, k); old = aimed_dmg(t, g)
        aoe_ev.append(dict(n=pull_of(t), t=t, kind='swap', gain=max(0.0, new - old), mana=118 - 115))
shared = sorted(t for t, sp, g in casts if sp in ('Multi-Shot', 'Aimed Shot'))
busy = sorted(t for t, sp, g in casts if sp != 'Auto Shot')
for n, a, b in PW:
    tt = a; last_free = None
    while tt <= b:
        allc = sorted(shared + [x['t'] for x in aoe_ev if x['kind'] == 'idle'])
        k = bisect.bisect_right(allc, tt) - 1
        off = k < 0 or tt - allc[k] >= 6
        gk = bisect.bisect_left(busy, tt - 1.5); gcd_free = not (gk < len(busy) and busy[gk] <= tt + 1.5)
        if off and gcd_free and ready(tt) >= 3 and zone(tt) == 'range' and mana_at(tt) >= 0.25 * MAXM:
            if last_free is None: last_free = tt
            if tt - last_free >= 2:
                aoe_ev.append(dict(n=n, t=tt, kind='idle', gain=MS_HIT * min(3, ready(tt)), mana=118)); last_free = None
        else: last_free = None
        tt += 1
# ---- sting
arc = [a for t, a, k, sp, g in her_dmg if sp == 'Arcane Shot']; ARC = sum(arc) / max(len(arc), 1) if arc else 130
arc_casts = [t for t, sp, g in casts if sp == 'Arcane Shot']
sting_ev = []
for t, sp, g in casts:
    if sp != 'Serpent Sting' or not g.startswith('Creature') or not pull_of(t): continue
    if died.get(g, 1e18) - t <= 6:
        k = bisect.bisect_right(arc_casts, t) - 1
        if k < 0 or t - arc_casts[k] >= 6:
            ticks = sum(a for tt, a, kk, s2, gg in her_dmg if s2 == 'Serpent Sting' and gg == g and t <= tt <= t + 16)
            sting_ev.append(dict(n=pull_of(t), t=t, kind='swap', gain=max(0.0, ARC - ticks), mana=14, ticks=ticks))
# ---- write rows
meta, series, crows = [], [], []
pl = {p['n']: p for p in P}
def her_series(n):
    a = next(x for x in PW if x[0] == n)[1]; dur = int(round(next(x for x in PW if x[0] == n)[2] - a))
    cum = [0] * (dur + 1)
    for t, amt, k, sp, g in her_dmg:
        if a <= t <= a + dur: cum[min(dur, int(t - a))] += amt
    for i in range(1, dur + 1): cum[i] += cum[i-1]
    mn = [mana_at(a + i) for i in range(dur + 1)]
    return a, dur, cum, mn
GROUP = {'Auto Shot': 'Auto Shot', 'Arcane Shot': 'Arcane Shot', 'Multi-Shot': 'Multi-Shot', 'Aimed Shot': 'Aimed Shot'}
def write(imp, title, how, evs, extra, swap=None, add_auto=False):
    by = collections.defaultdict(list)
    for e in evs: by[e['n']].append(e)
    run_gain = round(sum(e['gain'] for e in evs))
    if by: n = max(by, key=lambda k: sum(e['gain'] for e in by[k]))
    else: n = max(pl, key=lambda k: pl[k].get('a_dmg', 0))
    a, dur, cum, mn = her_series(n)
    add = [0.0] * (dur + 1); mcost = [0.0] * (dur + 1)
    for e in by.get(n, []):
        if 'a' in e:  # spread over the episode after the step-back
            s0 = int(e['a'] - a + 1.5); s1 = int(e['b'] - a) + 1
            span = max(1, s1 - s0)
            for i in range(max(0, s0), min(dur, s1) + 1): add[i] += e['gain'] / span; mcost[i] += e['mana'] / span
        else:
            i = max(0, min(dur, int(e['t'] - a))); add[i] += e['gain']; mcost[i] += e['mana']
    ca, cm = 0.0, 0.0
    for i in range(dur + 1):
        ca += add[i]; cm += mcost[i]
        series.append(dict(imp=imp, ver='actual', t=i, dmg=cum[i], mana=mn[i]))
        series.append(dict(imp=imp, ver='whatif', t=i, dmg=round(cum[i] + ca), mana=max(0, round(mn[i] - cm))))
    for t, sp, g in casts:
        if a <= t <= a + dur:
            crows.append(dict(imp=imp, ver='actual', t=round(t - a, 1), spell=sp, group=GROUP.get(sp, 'Other')))
            sp2 = sp
            if swap and sp == swap[0] and any(abs(e['t'] - t) < 0.01 for e in by.get(n, []) if e.get('kind') == 'swap'): sp2 = swap[1]
            crows.append(dict(imp=imp, ver='whatif', t=round(t - a, 1), spell=sp2, group=GROUP.get(sp2, 'Other')))
    for e in by.get(n, []):
        if e.get('kind') == 'idle': crows.append(dict(imp=imp, ver='whatif', t=round(e['t'] - a, 1), spell='Multi-Shot', group='Multi-Shot'))
        if 'a' in e:
            tt = e['a'] + 1.5
            while tt <= e['b']:
                crows.append(dict(imp=imp, ver='whatif', t=round(tt - a, 1), spell='Auto Shot', group='Auto Shot')); tt += 2.4
    g = round(sum(e['gain'] for e in by.get(n, [])))
    meta.append(dict(imp=imp, title=title, pull=n, label=pl[n]['label'], dur_s=dur, how=how, changes=len(by.get(n, [])), act_dmg=cum[-1], new_dmg=cum[-1] + g,
                     gain=g, gain_pct=round(100 * g / max(cum[-1], 1), 1), act_end_mana=mn[-1], new_end_mana=max(0, round(mn[-1] - sum(e['mana'] for e in by.get(n, [])))),
                     run_gain=run_gain, pulls_affected=len(by), run_gain_pct=round(100 * run_gain / max(sum(x[1] for x in her_dmg), 1), 1), **extra))
write('backup', 'Step back and shoot',
      'Each stretch where she was in melee with a mob that was hitting someone else is counted at her ranged damage rate from this run instead of her melee rate, after 1.5 s to step out.',
      ep, dict(pos_secs=round(sum(e['secs'] for e in ep)), pos_eps=len(ep), rate_range=round(R_RANGE, 1), rate_melee=round(R_MELEE, 1), melee_pct=round(100 * melee_s / max(melee_s + range_s, 1), 1)), add_auto=True)
write('aoe', 'Multi-Shot on packs',
      'Aimed Shots cast into 3+ mobs that had been on the tank 3+ s become Multi-Shots (shared 6 s cooldown), and the shared cooldown sitting ready on such a pack while she was at range with 25%+ mana becomes one Multi-Shot.',
      aoe_ev, dict(aoe_swaps=sum(1 for e in aoe_ev if e['kind'] == 'swap'), aoe_idle=sum(1 for e in aoe_ev if e['kind'] == 'idle'), aimed_total=len(aimed), ms_hit=round(MS_HIT), ms_casts=len(ms_casts)),
      swap=('Aimed Shot', 'Multi-Shot'))
write('sting', 'Skip stings on mobs about to die',
      'A Serpent Sting on a mob that died within 6 s, cast while Arcane Shot was ready, becomes an Arcane Shot. Damage only: it leaves out the Rapid Recuperation mana a sting gives.',
      sting_ev, dict(ss_swaps=len(sting_ev), ss_total=sum(1 for c in casts if c[1] == 'Serpent Sting'), arc_avg=round(ARC), ss_avg_dead=round(sum(e['ticks'] for e in sting_ev) / max(len(sting_ev), 1))),
      swap=('Serpent Sting', 'Arcane Shot'))
# Auto Shot gaps already count the seconds she stood in melee (Auto Shot stops there). Take that overlap out of the
# 'Keep Auto Shot going' estimate so the same seconds aren't counted twice; Step back carries them.
ex_old = {r['imp']: r for r in json.load(open(os.path.join(D, 'ex_meta.json')))['rows']}
auto = sorted(t for t, sp, g in casts if sp == 'Auto Shot')
gaps = sorted(b - a for a, b in zip(auto, auto[1:]) if b - a < 6)
SHOT = gaps[len(gaps)//2] if gaps else 2.5
if 'autoshot' in ex_old:
    a0 = ex_old['autoshot']
    raw = a0.get('run_gain_raw', a0['run_gain'])
    ov = min(raw, round(sum(max(0.0, min(10.0, e['secs']) - 1.5) for e in ep) / SHOT * a0.get('as_dmg', 100)))
    a0.update(run_gain_raw=raw, melee_overlap=ov, run_gain=raw - ov, run_gain_pct=round(100 * (raw - ov) / max(sum(x[1] for x in her_dmg), 1), 1))
    meta.append(a0)
for k in ('immune', 'drink'):
    if k in ex_old: ex_old[k]['run_gain_pct'] = round(100 * ex_old[k]['run_gain'] / max(sum(x[1] for x in her_dmg), 1), 1); meta.append(ex_old[k])
# merge into existing files
for f, new in (('ex_meta.json', meta), ('ex_series.json', series), ('ex_casts.json', crows)):
    p = os.path.join(D, f); d = json.load(open(p))
    mine = {m['imp'] for m in new} if f == 'ex_meta.json' else {'backup', 'aoe', 'sting'}
    keep = [r for r in d['rows'] if r.get('imp') not in mine]
    d['rows'] = keep + new; json.dump(d, open(p, 'w'))
for m in meta: print(f"{m['imp']:7s} run +{m['run_gain']:6,} ({m['run_gain_pct']}%) in {m['pulls_affected']} pulls; example pull {m['pull']} +{m['gain']}")
print('   aoe split: swaps', round(sum(e['gain'] for e in aoe_ev if e['kind']=='swap')), 'idle', round(sum(e['gain'] for e in aoe_ev if e['kind']=='idle')), sum(1 for e in aoe_ev if e['kind']=='idle'), 'windows')
print(f'rates: ranged {R_RANGE:.1f}/s at 8+ yd, melee {R_MELEE:.1f}/s; Multi-Shot hit {MS_HIT:.0f}, Arcane {ARC:.0f}')
