# Builds the "Improvements" examples: for each improvement, one real pull and a what-if version of it.
# Runs build_run_data.py first (same folder) for the parsed log, then models each change.
# Mana model: 24 mana/s regen only when 5+ s since his last mana-costing cast (measured from his refills);
# the what-if mana line is his real mana plus (modelled what-if minus modelled actual), so model error cancels.
import sys, os, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, 'build_run_data.py')).read())
SELF2 = open(os.path.abspath(__file__)).read()
REGEN, FLAY_COST, FLAY_LEN = 24.0, 70, 3.0
MAXM = max(x[2] for x in MS['a'])  # his max mana, read from the log
# his average Mind Flay tick and Shadow Word: Pain tick, from the log
ft = [h['amount'] for h in hits if h['spell'] == 'Mind Flay']; FLAY_TICK = sum(ft)/len(ft)
st_ = [h['amount'] for h in hits if h['spell'] == 'Shadow Word: Pain' and h['tick']]; SWP_TICK = sum(st_)/len(st_)
died = {}
for t, r in ev:
    if r[0] == 'UNIT_DIED': died[r[5]] = t
def model_mana(cs, dur, start):
    # cs: list of (t, cost); returns mana at each whole second
    out = []; m = start; last = -99; ev_ = sorted(cs); j = 0
    for s in range(int(dur)+4):
        while j < len(ev_) and ev_[j][0] < s+1:
            if ev_[j][1] > 0: m -= ev_[j][1]; last = ev_[j][0]
            j += 1
        if s+1 - last >= 5: m = min(MAXM, m+REGEN)
        out.append(m)
    return out
def real_mana(n, dur):
    pts = [x for x in amana if x['pull'] == n]; out = []
    for s in range(int(dur)+4):
        v = [x['mana'] for x in pts if x['t'] <= s]; out.append(v[-1] if v else pts[0]['mana'])
    return out
def build(n, new_casts, new_hits):
    p = P[n-1]; dur = p['dur_s']
    oc = [c for c in casts if c['pull'] == n]; oh = [h for h in hits if h['pull'] == n]
    rm = real_mana(n, dur); start = rm[0]
    ma = model_mana([(c['t'], c['cost']) for c in oc], dur, start)
    mw = model_mana([(c['t'], c['cost']) for c in new_casts], dur, start)
    ser = []
    for ver, hs, mm in (('actual', oh, rm), ('whatif', new_hits, [max(0, min(MAXM, rm[i]+mw[i]-ma[i])) for i in range(len(rm))])):
        for s in range(len(rm)):
            ser.append(dict(ver=ver, t=s, dmg=round(sum(h['amount'] for h in hs if h['t'] <= s)), mana=round(mm[s])))
    cs = [dict(ver='actual', t=c['t'], spell=c['spell'], group=c['group']) for c in oc] + [dict(ver='whatif', t=c['t'], spell=c['spell'], group=c['group']) for c in new_casts]
    a_d = sum(h['amount'] for h in oh); w_d = sum(h['amount'] for h in new_hits)
    return ser, cs, a_d, w_d, ser[len(rm)-1]['mana'], ser[-1]['mana']
def flay(t):
    c = dict(pull=None, t=round(t, 1), spell='Mind Flay', group='Mind Flay', target='', cost=FLAY_COST)
    hs = [dict(t=round(t+k, 1), spell='Mind Flay', group='Mind Flay', amount=round(FLAY_TICK), tick=True) for k in (1, 2, 3)]
    return c, hs
def swap_wand(n, floor, fill_idle):
    # replace wand shots (and, if fill_idle, empty stretches) with Mind Flay while modelled mana stays above floor
    p = P[n-1]; dur = p['dur_s']
    oc = [dict(c) for c in casts if c['pull'] == n]; oh = [dict(h) for h in hits if h['pull'] == n]
    rm = real_mana(n, dur); start = rm[0]; ma = model_mana([(c['t'], c['cost']) for c in oc], dur, start)
    nc, nh = list(oc), list(oh); free = 0.0; added = 0
    times = sorted(set([c['t'] for c in oc if c['spell'] == 'Wand'] + ([x/2 for x in range(int(dur*2))] if fill_idle else [])))
    for t in times:
        if t < free or t+FLAY_LEN > dur+1: continue
        busy = [c for c in nc if c['spell'] != 'Wand' and t-1.5 < c['t'] < t+FLAY_LEN]
        if busy: continue
        wand_here = [c for c in nc if c['spell'] == 'Wand' and t <= c['t'] < t+FLAY_LEN]
        if not fill_idle and not wand_here: continue
        mw = model_mana([(c['t'], c['cost']) for c in nc] + [(t, FLAY_COST)], dur, start)
        if min(rm[i]+mw[i]-ma[i] for i in range(int(t), len(rm))) < floor: continue
        rem = set(id(c) for c in wand_here)
        nc = [c for c in nc if id(c) not in rem]
        nh = [h for h in nh if not (h['spell'] == 'Wand' and t <= h['t'] < t+FLAY_LEN+0.5)]
        c, hs = flay(t); nc.append(c); nh += hs; free = t+FLAY_LEN; added += 1
    return sorted(nc, key=lambda c: c['t']), nh, added
def plague(n):
    oc = [dict(c) for c in casts if c['pull'] == n]; oh = [dict(h) for h in hits if h['pull'] == n]
    nc, nh, k = [], list(oh), 0
    for c in oc:
        if c['spell'] == 'Devouring Plague' and not any(h['spell'] == 'Devouring Plague' and c['t'] <= h['t'] <= c['t']+30 for h in oh):
            f, hs = flay(c['t']); nc.append(f); nh += hs; k += 1
        else: nc.append(c)
    return nc, nh, k
# Shadow Word: Pain gaps per mob (by its unique id): it fell off and was put back late, or never put back though the mob lived 6+ s more
sw = collections.defaultdict(list); op = {}
for t, r in ev:
    if len(r) > 10 and r[1] == AEN and r[10] == 'Shadow Word: Pain' and r[5].startswith('Creature'):
        if r[0] == 'SPELL_AURA_APPLIED': op[r[5]] = t
        elif r[0] == 'SPELL_AURA_REMOVED' and r[5] in op: sw[r[5]].append((op.pop(r[5]), t))
def swp(n):
    a, b = segs[n-1]; oc = [dict(c) for c in casts if c['pull'] == n]; nh = [dict(h) for h in hits if h['pull'] == n]
    gain_ticks = 0; nc = list(oc)
    for g, sp in sw.items():
        sp = [x for x in sp if a-1 <= x[0] <= b+1]
        if not sp: continue
        death = died.get(g)
        for i, (s0, e0) in enumerate(sp):
            nxt = sp[i+1][0] if i+1 < len(sp) else None
            if not nxt and death is None: continue
            stop = nxt if nxt else min(death, b)
            gap = stop - e0 - 1.0
            if gap >= 3 and (nxt or death - e0 >= 6):
                re_t = e0+1.0-a
                if not nxt: nc.append(dict(pull=n, t=round(re_t, 1), spell='Shadow Word: Pain', group='Shadow Word: Pain', target='', cost=155))
                else: nc = [c for c in nc if not (c['spell'] == 'Shadow Word: Pain' and abs(c['t']-(nxt-a)) < 0.6)] + [dict(pull=n, t=round(re_t, 1), spell='Shadow Word: Pain', group='Shadow Word: Pain', target='', cost=155)]
                k = int(gap // 3)
                for j in range(1, k+1): nh.append(dict(t=round(re_t+3*j, 1), spell='Shadow Word: Pain', group='Shadow Word: Pain', amount=round(SWP_TICK), tick=True))
                gain_ticks += k
    return sorted(nc, key=lambda c: c['t']), nh, gain_ticks
IMPS = []
def pick(fn, exclude=()):
    best = None; tot = 0
    for p in P:
        if p['a_dmg'] == 0: continue
        nc, nh, k = fn(p['n'])
        g = sum(h['amount'] for h in nh) - sum(h['amount'] for h in hits if h['pull'] == p['n'])
        tot += g
        if k and p['n'] not in exclude and (best is None or g > best[1]): best = (p['n'], g, nc, nh, k)
    return best, tot
def floor_for(n):
    nxt = P[n]['gap_s'] if n < len(P) else 60
    return min(0.4*MAXM, max(0, MAXM - REGEN*(nxt or 60) - 150))
spec = [
 ('flay', 'Mind Flay instead of wand', lambda n: swap_wand(n, 0.4*MAXM, False), 'Each stretch of wanding swapped for a Mind Flay channel while he stays above 40% mana.'),
 ('spend', 'End pulls with less mana', lambda n: swap_wand(n, floor_for(n), False), 'Wand time swapped for Mind Flay all the way down to the mana he gets back before the next pull, instead of stopping at 40%.'),
 ('plague', 'Skip Devouring Plague on immune mobs', plague, 'Each Devouring Plague the mob was immune to swapped for a Mind Flay.'),
 ('swp', 'Keep Shadow Word: Pain on every mob', swp, 'Shadow Word: Pain put back 1 second after it fell off a mob that was still alive.'),
]
meta_rows, ser_rows, cast_rows, used = [], [], [], []
for key, title, fn, how in spec:
    best_, tot = pick(fn, used)
    if best_ is None:
        meta_rows.append(dict(imp=key, title=title, pull=0, label='none', dur_s=0, how='Nothing like this happened in this run.', changes=0, act_dmg=0, new_dmg=0, gain=0, gain_pct=0, act_end_mana=0, new_end_mana=0, run_gain=0)); continue
    (n, g, nc, nh, k) = best_; used.append(n)
    ser, cs, a_d, w_d, a_end, w_end = build(n, nc, nh)
    p = P[n-1]
    meta_rows.append(dict(imp=key, title=title, pull=n, label=p['label'] if p['boss'] else 'Trash', dur_s=p['dur_s'], how=how, changes=k,
        act_dmg=a_d, new_dmg=w_d, gain=w_d-a_d, gain_pct=round(100*(w_d-a_d)/a_d, 1) if a_d else 0, act_end_mana=a_end, new_end_mana=w_end, run_gain=round(tot)))
    ser_rows += [dict(imp=key, **s) for s in ser]; cast_rows += [dict(imp=key, **c) for c in cs]
meta2 = [dict(label='build_examples.py', value=SELF2, type='code', lang='python'), dict(label='build_run_data.py', value=SELF, type='code', lang='python'),
         dict(label='Input', value=os.path.basename(LOG)), dict(label='Assumptions', value=f'Regen {REGEN} mana/s outside the 5-second rule; Mind Flay {FLAY_COST} mana, 3 ticks of {round(FLAY_TICK)}; Shadow Word: Pain tick {round(SWP_TICK)}.')]
json.dump(dict(rows=meta_rows, meta=meta2), open(f'{OUT}/ex_meta.json', 'w'))
json.dump(dict(rows=ser_rows, meta=meta2), open(f'{OUT}/ex_series.json', 'w'))
json.dump(dict(rows=cast_rows, meta=meta2), open(f'{OUT}/ex_casts.json', 'w'))
for m in meta_rows: print({k: v for k, v in m.items() if k != 'how'})
