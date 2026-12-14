# Builds Haller's (healer) dashboard data from a combat log: healing per pull and by spell, every cast and heal,
# mana, party health, where healing went, and the what-if examples for the Improvements view.
# Runs build_run_data.py (same folder) first for the parsed log and pulls.
import sys, os, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, 'build_run_data.py')).read())
SELF4 = open(os.path.abspath(__file__)).read()
WHO = {g: k for g, k in G.items()}
short = lambda k: NAMES[k].split('-')[0]
LABEL = {'Tank': short('Tank') + ' (tank)', 'Aeneran': short('Aeneran'), 'Ret': short('Ret'), 'Hunter': short('Hunter'), 'Haller': short('Haller')}
HEALS = ['Power Word: Shield', 'Renew', 'Heal', 'Lesser Heal']
def hgrp(s): return s if s in HEALS else 'Other heals'
def cgrp(s):
    if s in HEALS: return s
    if s == 'Shoot': return 'Wand'
    if s == 'Dispel Magic': return 'Dispel'
    if s in ('Shadow Word: Pain', 'Holy Fire', 'Devouring Plague', 'Smite', 'Mind Blast'): return 'Damage spells'
    if s in ('Flash Heal', 'Prayer of Healing', 'Greater Heal'): return 'Other heals'
    return 'Buffs and utility'
MAXH = max(x[2] for x in MS['h'])
hcasts, hheals, hmana, phealth, ptaken, hdet = [], [], [], [], collections.Counter(), collections.defaultdict(lambda: dict(healing=0, overheal=0, casts=0, mana=0))
hp = {n: dict(heal=0, overheal=0, absorbed=0, mana_spent=0, shots=0, dmg_done=0) for n in range(1, len(P)+1)}
for t, r in ev:
    i = seg(t)
    if i is None or len(r) < 11: continue
    n = i+1; t0 = segs[i][0]; e = r[0]
    if e == 'SPELL_CAST_SUCCESS' and r[1] == HAL:
        a = adv(r); c = a['cost'] if a else 0
        sp = 'Wand' if r[10] == 'Shoot' else r[10]
        hcasts.append(dict(pull=n, t=round(t-t0, 1), spell=sp, group=cgrp(r[10]), target=LABEL.get(WHO.get(r[5]), r[6] if r[6] not in ('nil', '') else ''), cost=c))
        hp[n]['mana_spent'] += c; hdet[(n, sp)]['casts'] += 1; hdet[(n, sp)]['mana'] += c
        if r[10] == 'Shoot': hp[n]['shots'] += 1
    if e in ('SPELL_HEAL', 'SPELL_PERIODIC_HEAL') and r[1] == HAL:
        a = adv(r); s = a['suf']; eff = int(r[s])-int(r[s+2]); ov = int(r[s+2])
        hheals.append(dict(pull=n, t=round(t-t0, 1), spell=r[10], group=hgrp(r[10]), target=LABEL.get(WHO.get(r[5]), r[6]), amount=eff, overheal=ov))
        hp[n]['heal'] += eff; hp[n]['overheal'] += ov; hdet[(n, r[10])]['healing'] += eff; hdet[(n, r[10])]['overheal'] += ov
    if e == 'SPELL_ABSORBED' and HAL in r and 'Power Word: Shield' in r:
        j = r.index('Power Word: Shield'); v = int(r[j+2])
        hheals.append(dict(pull=n, t=round(t-t0, 1), spell='Power Word: Shield', group='Power Word: Shield', target=LABEL.get(WHO.get(r[5]), r[6]), amount=v, overheal=0))
        hp[n]['absorbed'] += v; hdet[(n, 'Power Word: Shield')]['healing'] += v
    if e in DMG and r[1] == HAL and r[5].startswith('Creature'):
        v = dmg(r)
        if v: hp[n]['dmg_done'] += v[0]-v[1]
    if e in DMG and r[5] in G and r[1].startswith('Creature'):
        v = dmg(r)
        if v: ptaken[(n, LABEL[WHO[r[5]]])] += v[0]
    a = adv(r)
    if a and a['guid'] in G and a['maxhp'] > 0:
        try: cur = int(r[(9 if e.startswith('SWING_') else 12)+2])
        except ValueError: cur = None
        if cur is not None: phealth.append((n, round((t-t0)*2)/2, LABEL[WHO[a['guid']]], round(100*cur/a['maxhp'])))
# thin party health to one point per member per 0.5 s
seen = set(); ph = []
for n, tt, w, pct in phealth:
    if (n, tt, w) in seen: continue
    seen.add((n, tt, w)); ph.append(dict(pull=n, t=tt, who=w, pct=pct))
for i, (a, b) in enumerate(segs):
    last = None
    for t, pw, mx in MS['h']:
        if a-1 <= t <= b+3:
            ts = round(t-a)
            if ts != last: hmana.append(dict(pull=i+1, t=ts, mana=pw)); last = ts
pulls = []
for p in P:
    h = hp[p['n']]
    pulls.append(dict(n=p['n'], start_s=p['start_s'], dur_s=p['dur_s'], gap_s=p['gap_s'], label=p['label'], boss=p['boss'], enemies=p['enemies'],
        healing=h['heal']+h['absorbed'], heal=h['heal'], absorbed=h['absorbed'], overheal=h['overheal'], hps=round((h['heal']+h['absorbed'])/max(p['dur_s'], 1)),
        mana_spent=h['mana_spent'], mana_start=p['h_mana_start'], mana_low=p['h_mana_low'], mana_end=p['h_mana_end'], wand_s=round(h['shots']*1.39), dmg_done=h['dmg_done'],
        dmg_taken=p['dmg_taken'], note=''))
details = [dict(pull=n, spell=s, group=hgrp(s) if v['healing'] or s in HEALS else cgrp(s), **v) for (n, s), v in sorted(hdet.items())]
taken = [dict(pull=n, who=w, taken=v) for (n, w), v in sorted(ptaken.items())]
run_mana = [dict(t_s=x['t_s'], mana=x['haller']) for x in mana]
# ---------- what-ifs ----------
# per Renew application and per Shield: what it actually did
rn = []; ap = {}
for t, r in ev:
    if len(r) < 11 or r[1] != HAL: continue
    if r[10] == 'Renew' and r[0] in ('SPELL_AURA_APPLIED', 'SPELL_AURA_REFRESH'): ap[r[5]] = dict(t=t, eff=0, ov=0); rn.append(ap[r[5]])
    if r[10] == 'Renew' and r[0] in ('SPELL_PERIODIC_HEAL', 'SPELL_HEAL') and r[5] in ap:
        a = adv(r); s = a['suf']; ap[r[5]]['eff'] += int(r[s])-int(r[s+2]); ap[r[5]]['ov'] += int(r[s+2])
sh = []; op = {}
for t, r in ev:
    if len(r) < 11: continue
    if r[1] == HAL and r[10] == 'Power Word: Shield' and r[0] in ('SPELL_AURA_APPLIED', 'SPELL_AURA_REFRESH'):
        op[r[5]] = dict(t=t, abs=0, tgt=r[5]); sh.append(op[r[5]])
    if r[0] == 'SPELL_ABSORBED' and HAL in r and 'Power Word: Shield' in r and r[5] in op:
        j = r.index('Power Word: Shield'); op[r[5]]['abs'] += int(r[j+2])
    if r[1] == HAL and r[10] == 'Power Word: Shield' and r[0] == 'SPELL_AURA_REMOVED': op.pop(r[5], None)
REGEN = 24.0
def model(cs, dur, start, mx=MAXH):
    out = []; m = start; last = -99; j = 0; cs = sorted(cs)
    for s_ in range(int(dur)+4):
        while j < len(cs) and cs[j][0] < s_+1:
            if cs[j][1] > 0: m -= cs[j][1]; last = cs[j][0]
            j += 1
        if s_+1-last >= 5: m = min(mx, m+REGEN)
        out.append(m)
    return out
def realm(n, dur):
    pts = [x for x in hmana if x['pull'] == n]; out = []
    for s_ in range(int(dur)+4):
        v = [x['mana'] for x in pts if x['t'] <= s_]; out.append(v[-1] if v else pts[0]['mana'])
    return out
def whatif(n, drop):
    # drop: set of (t, spell) casts removed (rounded t); heal events from them removed via drop_heal(t_event, spell)
    p = P[n-1]; dur = p['dur_s']
    oc = [c for c in hcasts if c['pull'] == n]; oh = [h for h in hheals if h['pull'] == n]
    nc = [c for c in oc if (c['t'], c['spell']) not in drop['casts']]
    nh = [h for h in oh if not drop['heal'](h)]
    rm = realm(n, dur); ma = model([(c['t'], c['cost']) for c in oc], dur, rm[0]); mw = model([(c['t'], c['cost']) for c in nc], dur, rm[0])
    ser = []
    for ver, hs, mm in (('actual', oh, rm), ('whatif', nh, [max(0, min(MAXH, rm[k]+mw[k]-ma[k])) for k in range(len(rm))])):
        for s_ in range(len(rm)): ser.append(dict(ver=ver, t=s_, healing=sum(h['amount'] for h in hs if h['t'] <= s_), mana=round(mm[s_])))
    cs = [dict(ver='actual', t=c['t'], spell=c['spell'], group=c['group']) for c in oc] + [dict(ver='whatif', t=c['t'], spell=c['spell'], group=c['group']) for c in nc]
    saved = sum(c['cost'] for c in oc) - sum(c['cost'] for c in nc)
    return ser, cs, dict(act_heal=sum(h['amount'] for h in oh), new_heal=sum(h['amount'] for h in nh), mana_saved=saved,
                         act_low=round(min(rm)), new_low=ser[-1]['mana'] and round(min(x['mana'] for x in ser if x['ver'] == 'whatif')), act_end=rm[-1], new_end=ser[-1]['mana'])
def renew_drop(n):
    a, b = segs[n-1]; bad = [x for x in rn if a-0.5 <= x['t'] <= b and x['ov'] > x['eff']]
    keys = set((round(x['t']-a, 1), 'Renew') for x in bad)
    # heals from those Renews: same target within 15 s; match by application time window
    wins = [(x['t']-a, x['t']-a+15.5) for x in bad]
    tg = {}
    for x in bad: pass
    def dh(h): return h['spell'] == 'Renew' and any(lo <= h['t'] <= hi for lo, hi in wins) and False
    return dict(casts=keys, heal=lambda h: False), bad
def shield_drop(n):
    a, b = segs[n-1]; bad = [x for x in sh if a-0.5 <= x['t'] <= b and x['abs'] < 50]
    return dict(casts=set((round(x['t']-a, 1), 'Power Word: Shield') for x in bad), heal=lambda h: False), bad
def plague_drop(n):
    a, b = segs[n-1]; bad = [c for c in hcasts if c['pull'] == n and c['spell'] == 'Devouring Plague']
    return dict(casts=set((c['t'], 'Devouring Plague') for c in bad), heal=lambda h: False), bad
# Renews that were mostly overheal: their effective healing is lost in the what-if (counted in lost_heal)
def lost(n, kind, bad):
    if kind == 'renew': return sum(x['eff'] for x in bad)
    if kind == 'shield': return sum(x['abs'] for x in bad)
    return 0
spec = [('renew', 'Fewer wasted Renews', renew_drop, 'Every Renew that healed less than it overhealed is left out.'),
        ('shield', 'Shields that soaked nothing', shield_drop, 'Every Power Word: Shield that absorbed under 50 damage is left out.'),
        ('plague', 'Skip Devouring Plague on immune mobs', plague_drop, 'His Devouring Plague casts, which hit immune mobs, are left out.')]
xm, xs, xc = [], [], []
for key, title, fn, how in spec:
    best = None; run_saved = 0; run_lost = 0; run_n = 0
    for p in P:
        d, bad = fn(p['n'])
        if not bad: continue
        ser, cs, res = whatif(p['n'], d)
        lh = lost(p['n'], key, bad); run_saved += res['mana_saved']; run_lost += lh; run_n += len(bad)
        score = res['mana_saved'] - lh/3
        if best is None or score > best[0]: best = (score, p['n'], ser, cs, res, lh, len(bad))
    if best is None:
        xm.append(dict(imp=key, title=title, pull=0, label='none', dur_s=0, how='Nothing like this happened in this run.', changes=0, lost_heal=0, mana_saved=0, act_heal=0, new_heal=0, act_end=0, new_end=0, act_low=0, new_low=0, run_saved=0, run_lost=0, run_count=0, run_heals=0)); continue
    _, n, ser, cs, res, lh, k = best
    # the what-if healing line drops the lost effective healing from those casts at their times
    a = segs[n-1][0]
    if key in ('renew', 'shield'):
        d, bad = fn(n)
        for x in ser:
            if x['ver'] == 'whatif': x['healing'] -= sum((b_['eff'] if key == 'renew' else b_['abs']) for b_ in bad if b_['t']-a + (15 if key == 'renew' else 3) <= x['t']) + sum(min(1, max(0, (x['t']-(b_['t']-a))/(15 if key == 'renew' else 3)))*(b_['eff'] if key == 'renew' else b_['abs']) for b_ in bad if 0 < x['t']-(b_['t']-a) < (15 if key == 'renew' else 3))
    p = P[n-1]
    xm.append(dict(imp=key, title=title, pull=n, label=p['label'] if p['boss'] else 'Trash', dur_s=p['dur_s'], how=how, changes=k, lost_heal=lh,
                   mana_saved=res['mana_saved'], act_heal=res['act_heal'], new_heal=res['act_heal']-lh, act_end=res['act_end'], new_end=res['new_end'],
                   act_low=res['act_low'], new_low=res['new_low'], run_saved=run_saved, run_lost=run_lost, run_count=run_n, run_heals=round(run_saved/255)))
    xs += [dict(imp=key, **x) for x in ser]; xc += [dict(imp=key, **c) for c in cs]
meta = [dict(label='build_haller.py', value=SELF4, type='code', lang='python'), dict(label='build_run_data.py', value=SELF, type='code', lang='python'),
        dict(label='Input', value=os.path.basename(LOG)), dict(label='Assumptions', value='What-ifs: regen 24 mana/s outside the 5-second rule; removed casts cost nothing and their effective healing is lost.')]
party = [dict(who=LABEL[k], key=k, order=i) for i, k in enumerate(['Tank', 'Ret', 'Aeneran', 'Hunter', 'Haller']) if k in NAMES]
out = dict(party=party, h_pulls=pulls, h_details=details, h_casts=hcasts, h_heals=hheals, h_mana=hmana, h_run_mana=run_mana, party_health=ph, party_taken=taken, hx_meta=xm, hx_series=xs, hx_casts=xc)
for k, v in out.items(): json.dump(dict(rows=v, meta=meta), open(f'{OUT}/{k}.json', 'w'))
for m in xm: print({k: v for k, v in m.items() if k != 'how'})
print({k: len(v) for k, v in out.items()})
