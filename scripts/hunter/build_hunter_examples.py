# Builds the Improvements what-ifs for Moray (hunter). Runs build_run_data.py (same folder, hunter version) first.
# Mana model: 16.6 mana/s regen when 5+ s since his last mana-costing cast (measured from his refills); max mana 1,245.
# The what-if mana line is his real mana plus (modelled what-if minus modelled actual), so model error cancels.
import sys, os, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, 'build_run_data.py')).read())
SELF2 = open(os.path.abspath(__file__)).read()
REGEN = 16.6
MAXM = max(x[2] for x in MS['a'])  # his max mana, read from the log
MS_COST, MS_CD = 108, 10.0
MS_DMG = sum(h['amount'] for h in hits if h['spell'] == 'Multi-Shot') / max(1, len([c for c in casts if c['spell'] == 'Multi-Shot']))
AS_HITS = [h['amount'] for h in hits if h['spell'] == 'Auto Shot']; AS_DMG = sum(AS_HITS) / len(AS_HITS); AS_INT = 1.55
# pet: Crouton's damage per pull. She has Lone Wolf (+15% damage with all attacks while no pet is out), so the what-if is the reverse: dismiss him.
LONE_WOLF = 0.15
PET = set(r[5] for t, r in ev if r[0] == 'SPELL_SUMMON' and r[1] == AEN)
petd = collections.Counter()
for t, r in ev:
    if r[0] in DMG and r[1] in PET and r[5].startswith('Creature'):
        i = seg(t); v = dmg(r)
        if i is not None and v: petd[i+1] += v[0]-v[1]
pet_pulls = [n for n in petd if petd[n] > 0]
PET_DPS = sum(petd.values()) / max(1, sum(P[n-1]['dur_s'] for n in pet_pulls))
# casts that hit an immune mob: SPELL_MISSED ... IMMUNE by him
imm = collections.defaultdict(list)
for t, r in ev:
    if r[1] == AEN and r[0] == 'SPELL_MISSED' and len(r) > 12 and r[12] == 'IMMUNE':
        i = seg(t)
        if i is not None: imm[i+1].append((round(t-segs[i][0], 1), r[10]))
def model(cs, dur, start):
    out = []; m = start; last = -99; j = 0; cs = sorted(cs)
    for s_ in range(int(dur)+4):
        while j < len(cs) and cs[j][0] < s_+1:
            if cs[j][1] > 0: m -= cs[j][1]; last = cs[j][0]
            j += 1
        if s_+1-last >= 5: m = min(MAXM, m+REGEN)
        out.append(m)
    return out
def realm(n, dur):
    pts = [x for x in amana if x['pull'] == n]; out = []
    for s_ in range(int(dur)+4):
        v = [x['mana'] for x in pts if x['t'] <= s_]; out.append(v[-1] if v else (pts[0]['mana'] if pts else MAXM))
    return out
def add_multishots(n, nc, nh, start_bonus=0, budget=10**9):
    # spend spare mana on extra Multi-Shots, respecting its cooldown and keeping modelled mana >= 0
    p = P[n-1]; dur = p['dur_s']; rm = realm(n, dur); start = rm[0]
    oc = [c for c in casts if c['pull'] == n]; ma = model([(c['t'], c['cost']) for c in oc], dur, start)
    used = sorted(c['t'] for c in nc if c['spell'] == 'Multi-Shot'); added = 0
    for t in [x/2 for x in range(2, int(dur*2))]:
        if (added+1)*MS_COST > budget: break
        if any(abs(t-u) < MS_CD for u in used): continue
        mw = model([(c['t'], c['cost']) for c in nc] + [(t, MS_COST)], dur, start+start_bonus)
        if min(rm[k]+mw[k]-ma[k] for k in range(int(t), len(rm))) < 0: continue
        nc.append(dict(pull=n, t=t, spell='Multi-Shot', group='Multi-Shot', target='', cost=MS_COST))
        nh.append(dict(pull=n, t=round(t+0.3, 1), spell='Multi-Shot', group='Multi-Shot', amount=round(MS_DMG), tick=False))
        used.append(t); used.sort(); added += 1
    return nc, nh, added
def immune(n):
    oc = [dict(c) for c in casts if c['pull'] == n]; oh = [dict(h) for h in hits if h['pull'] == n]
    bad = imm.get(n, []); keys = set()
    for t, sp in bad:
        m = [c for c in oc if c['spell'] == sp and abs(c['t']-t) < 0.6 and id(c) not in keys]
        if m: keys.add(id(m[0]))
    nc = [c for c in oc if id(c) not in keys]
    if not keys: return nc, oh, 0
    saved = sum(c['cost'] for c in oc if id(c) in keys)
    nc, nh, add = add_multishots(n, nc, list(oh), budget=saved)
    return nc, nh, len(keys)
def autoshot(n):
    oc = [dict(c) for c in casts if c['pull'] == n]; oh = [dict(h) for h in hits if h['pull'] == n]
    sh = sorted(c['t'] for c in oc if c['spell'] == 'Auto Shot'); aim = [c['t'] for c in oc if c['spell'] == 'Aimed Shot']
    nc, nh, k = list(oc), list(oh), 0
    for x, y in zip(sh, sh[1:]):
        if y-x > 3.5 and not any(x-0.5 <= q <= y+0.5 for q in aim):
            t = x+AS_INT; stop = min(y, x+10)
            while t < stop-0.5:
                nc.append(dict(pull=n, t=round(t, 1), spell='Auto Shot', group='Auto Shot', target='', cost=0))
                nh.append(dict(pull=n, t=round(t+0.3, 1), spell='Auto Shot', group='Auto Shot', amount=round(AS_DMG), tick=False)); t += AS_INT; k += 1
    return nc, nh, k
def pet(n):
    """Crouton dismissed: her own hits get Lone Wolf's +15%; his damage in that pull is lost (counted separately as pet_lost)."""
    oc = [dict(c) for c in casts if c['pull'] == n]; oh = [dict(h) for h in hits if h['pull'] == n]
    if n not in pet_pulls or P[n-1]['a_dmg'] == 0: return oc, oh, 0
    nh = [dict(h, amount=round(h['amount'] * (1 + LONE_WOLF))) for h in oh]
    return oc, nh, 1
def drink(n):
    oc = [dict(c) for c in casts if c['pull'] == n]; oh = [dict(h) for h in hits if h['pull'] == n]
    p = P[n-1]; rm = realm(n, p['dur_s'])
    if rm[0] >= 0.4*MAXM or p['a_dmg'] == 0: return oc, oh, 0
    nc, nh, add = add_multishots(n, list(oc), list(oh), start_bonus=MAXM-rm[0], budget=MAXM-rm[0])
    return nc, nh, add
def build(n, nc, nh, bonus=0):
    p = P[n-1]; dur = p['dur_s']; oc = [c for c in casts if c['pull'] == n]; oh = [h for h in hits if h['pull'] == n]
    rm = realm(n, dur); ma = model([(c['t'], c['cost']) for c in oc], dur, rm[0]); mw = model([(c['t'], c['cost']) for c in nc], dur, rm[0]+bonus)
    ser = []
    for ver, hs, mm in (('actual', oh, rm), ('whatif', nh, [max(0, min(MAXM, rm[k]+mw[k]-ma[k])) for k in range(len(rm))])):
        for s_ in range(len(rm)): ser.append(dict(ver=ver, t=s_, dmg=round(sum(h['amount'] for h in hs if h['t'] <= s_)), mana=round(mm[s_])))
    cs = [dict(ver='actual', t=c['t'], spell=c['spell'], group=c['group']) for c in oc] + [dict(ver='whatif', t=c['t'], spell=c['spell'], group=c['group']) for c in nc]
    return ser, cs, sum(h['amount'] for h in oh), sum(h['amount'] for h in nh), ser[len(rm)-1]['mana'], ser[-1]['mana']
spec = [('immune', 'Stop casting into immunities', immune, 'Every Hunter’s Mark, Serpent Sting, Arcane Shot, Concussive Shot and Scorpid Sting that hit an immune mob is left out, and only that saved mana goes on extra Multi-Shots when it’s off cooldown.'),
        ('autoshot', 'Keep Auto Shot going', autoshot, 'Each gap of over 3.5 s between Auto Shots (not caused by Aimed Shot) is filled with Auto Shots, up to 10 s per gap.'),
        ('drink', 'Start pulls with mana', drink, 'She starts the pull at full mana instead of under 40%, and spends the extra on Multi-Shots.')]
xm, xs, xc = [], [], []
imm_mana = 0; imm_n = 0
for n, lst in imm.items():
    for t, sp in lst:
        m = [c for c in casts if c['pull'] == n and c['spell'] == sp and abs(c['t']-t) < 0.6]
        if m: imm_mana += m[0]['cost']; imm_n += 1
for key, title, fn, how in spec:
    best = None; tot = 0; cnt = 0
    for p in P:
        nc, nh, k = fn(p['n'])
        if not k: continue
        g = sum(h['amount'] for h in nh) - sum(h['amount'] for h in hits if h['pull'] == p['n']); tot += g; cnt += 1
        if best is None or g > best[1]: best = (p['n'], g, nc, nh, k)
    if best is None:
        xm.append(dict(imp=key, title=title, pull=0, label='none', dur_s=0, how='Nothing like this happened in this run.', changes=0, act_dmg=0, new_dmg=0, gain=0, gain_pct=0, act_end_mana=0, new_end_mana=0, run_gain=0, pulls_affected=0, start_mana=0, imm_casts=imm_n, imm_mana=imm_mana, pet_dps=round(PET_DPS, 1), as_dmg=round(AS_DMG), ms_dmg=round(MS_DMG))); continue
    n, g, nc, nh, k = best
    bonus = (MAXM - realm(n, P[n-1]['dur_s'])[0]) if key == 'drink' else 0
    ser, cs, a_d, w_d, a_end, w_end = build(n, nc, nh, bonus)
    p = P[n-1]
    xm.append(dict(imp=key, title=title, pull=n, label=p['label'] if p['boss'] else 'Trash', dur_s=p['dur_s'], how=how, changes=k, act_dmg=a_d, new_dmg=w_d, gain=w_d-a_d,
                   gain_pct=round(100*(w_d-a_d)/a_d, 1) if a_d else 0, act_end_mana=a_end, new_end_mana=w_end, run_gain=round(tot), pulls_affected=cnt,
                   start_mana=realm(n, p['dur_s'])[0], imm_casts=imm_n, imm_mana=imm_mana, pet_dps=round(PET_DPS, 1), as_dmg=round(AS_DMG), ms_dmg=round(MS_DMG)))
    if key == 'pet':
        rp = round(sum(petd[q] for q in pet_pulls)); xm[-1].update(pet_lost=round(petd[n]), net=w_d - a_d - round(petd[n]), run_pet=rp, run_net=round(tot) - rp,
            pet_pulls=len(pet_pulls), lone_wolf_pct=round(100 * LONE_WOLF))
    xs += [dict(imp=key, **x) for x in ser]; xc += [dict(imp=key, **c) for c in cs]
meta2 = [dict(label='build_hunter_examples.py', value=SELF2, type='code', lang='python'), dict(label='build_run_data.py', value=SELF, type='code', lang='python'),
         dict(label='Input', value=os.path.basename(LOG)), dict(label='Assumptions', value=f'Regen {REGEN} mana/s outside the 5-second rule; max mana {MAXM}; Multi-Shot {MS_COST} mana, {MS_CD:.0f} s cooldown, {round(MS_DMG)} damage; Auto Shot every {AS_INT} s for {round(AS_DMG)}; pet {PET_DPS:.1f} damage per second; Lone Wolf +{round(100*LONE_WOLF)}% with no pet out.')]
json.dump(dict(rows=xm, meta=meta2), open(f'{OUT}/ex_meta.json', 'w'))
json.dump(dict(rows=xs, meta=meta2), open(f'{OUT}/ex_series.json', 'w'))
json.dump(dict(rows=xc, meta=meta2), open(f'{OUT}/ex_casts.json', 'w'))
for m in xm: print({k: v for k, v in m.items() if k != 'how'})
