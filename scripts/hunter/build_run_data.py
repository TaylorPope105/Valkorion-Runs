# Builds the Dalaran run timeline datasets from a WoW combat log (advanced logging on).
import csv, re, json, collections, bisect, sys, os
LOG = sys.argv[1]; OUT = sys.argv[2]
SELF = open(__file__).read()
ev = []
for line in open(LOG, encoding='utf-8', errors='replace'):
    m = re.match(r'\d+/\d+/\d+ (\d+):(\d+):(\d+\.\d+)\S*\s\s(.*)', line.rstrip('\n'))
    if m: ev.append((int(m.group(1))*3600+int(m.group(2))*60+float(m.group(3)), next(csv.reader([m.group(4)]))))
# Hunter build: the player analysed is keyed 'Aeneran' internally (the 'a_' fields); here that is Moray the hunter.
# Edit these to match the group in the log: full names as they appear in it (Name-Realm-Normal-US).
# Only 'Aeneran' (the player analysed) is required; 'Haller' is the healer whose cost is measured, 'Tank' the tank.
NAMES = {'Haller':'Haller-Valkorion-Normal-US','Tank':'Abyssal-Moonstorm-Normal-US','Shadow':'Aeneran-Valkorion-Normal-US','Aeneran':'Moray-Valkorion-Normal-US','Ret':'William-Sturgeon-Normal-US'}
# Per-run overrides, e.g. VALK_PARTY='{"Tank":"Psyiick-Alts-Normal-US","Ret":"Battle-Ajnin-Normal-US"}'
NAMES.update(json.loads(os.environ.get('VALK_PARTY', '{}')))
G = {}
for t, r in ev:
    for i in (1, 5):
        if len(r) > i+1 and r[i+1] in NAMES.values(): G[r[i]] = [k for k, v in NAMES.items() if v == r[i+1]][0]
pick = lambda who: next((g for g, k in G.items() if k == who), 'absent-' + who)  # a role not in this log just matches nothing
HAL = pick('Haller'); AEN = pick('Aeneran'); TANK = pick('Tank')
if AEN.startswith('absent'): sys.exit('Aeneran-Valkorion-Normal-US is not in this log: edit NAMES at the top of build_run_data.py')
DMG = ('SWING_DAMAGE','SPELL_DAMAGE','SPELL_PERIODIC_DAMAGE','RANGE_DAMAGE')
def adv(r):
    s = 9 if r[0].startswith('SWING_') else 12 if r[0].startswith(('SPELL_','RANGE_')) else None
    if s is None or len(r) < s+19 or r[s] in ('0000000000000000',''): return None
    try: return dict(guid=r[s], maxhp=int(r[s+3]), pw=int(r[s+11]), maxpw=int(r[s+12]), cost=int(r[s+13]), suf=s+19)
    except ValueError: return None
def dmg(r):
    a = adv(r)
    return (int(r[a['suf']]), max(0, int(r[a['suf']+2]))) if a else None
# Pulls: party-vs-creature damage with no gap over 8 s
act = sorted(t for t, r in ev if r[0] in DMG and ((r[1] in G and r[5].startswith('Creature')) or (r[5] in G and r[1].startswith('Creature'))))
segs = []; st = last = act[0]
for t in act[1:]:
    if t-last > 8: segs.append((st, last)); st = t
    last = t
segs.append((st, last))
segs = [s for s in segs if s[1]-s[0] >= 4]
enc = [(t, r[2]) for t, r in ev if r[0] == 'ENCOUNTER_START']
def seg(t):
    for i, (a, b) in enumerate(segs):
        if a-0.5 <= t <= b+0.5: return i
def series(g):
    return [(t, a['pw'], a['maxpw']) for t, r in ev for a in [adv(r)] if a and a['guid'] == g and a['maxpw'] > 300]
MS = {'h': series(HAL), 'a': series(AEN)}
def at(sr, t):
    i = bisect.bisect_right([x[0] for x in sr], t)-1
    return sr[max(i, 0)][1]
T0 = segs[0][0]
P = [dict(n=i+1, start_s=round(a-T0), dur_s=round(b-a), gap_s=None if i == 0 else round(a-segs[i-1][1]), label='Trash', boss=False,
          enemies=collections.Counter(), enemy_hp=0, dmg_taken=0, dmg_tank=0, group_dmg=0, h_heal=0, h_overheal=0, h_shield=0, h_mana_spent=0,
          a_dmg=0, a_mana_spent=0, a_shots=0) for i, (a, b) in enumerate(segs)]
for t, name in enc:
    i = seg(t+2)
    if i is not None: P[i]['label'] = name; P[i]['boss'] = True
det = collections.defaultdict(lambda: [0, 0])
seen = set()
for t, r in ev:
    i = seg(t)
    if i is None: continue
    p = P[i]; e = r[0]
    if e in DMG:
        v = dmg(r)
        if not v: continue
        amt, ok = v
        if r[1] in G and r[5].startswith('Creature'):
            p['group_dmg'] += amt-ok
            if r[5] not in seen:
                a = adv(r)
                if a and a['guid'] == r[5]: seen.add(r[5]); p['enemies'][r[6]] += 1; p['enemy_hp'] += a['maxhp']
            if r[1] == AEN:
                nm = 'Auto Shot' if e == 'RANGE_DAMAGE' else 'Melee' if e == 'SWING_DAMAGE' else r[10]
                p['a_dmg'] += amt-ok; det[(p['n'], 'Aeneran', 'damage', nm)][0] += amt-ok
        if r[5] in G and r[1].startswith('Creature'):
            p['dmg_taken'] += amt
            if r[5] == TANK: p['dmg_tank'] += amt
    if e in ('SPELL_HEAL','SPELL_PERIODIC_HEAL') and r[1] == HAL:
        a = adv(r); s = a['suf']; eff = int(r[s])-int(r[s+2])
        p['h_heal'] += eff; p['h_overheal'] += int(r[s+2]); det[(p['n'], 'Haller', 'healing', r[10])][0] += eff
    if e == 'SPELL_ABSORBED' and HAL in r and 'Power Word: Shield' in r:
        j = r.index('Power Word: Shield'); p['h_shield'] += int(r[j+2]); det[(p['n'], 'Haller', 'healing', 'Power Word: Shield (absorbed)')][0] += int(r[j+2])
    if e == 'SPELL_CAST_SUCCESS' and r[1] in (HAL, AEN):
        a = adv(r); c = a['cost'] if a else 0; who = 'Haller' if r[1] == HAL else 'Aeneran'
        p['h_mana_spent' if who == 'Haller' else 'a_mana_spent'] += c
        if who == 'Aeneran' and r[10] == 'Auto Shot': p['a_shots'] += 1
        det[(p['n'], who, 'casts', r[10])][1] += 1; det[(p['n'], who, 'casts', r[10])][0] += c
rows = []
for i, ((a, b), p) in enumerate(zip(segs, P)):
    for k, sr in MS.items():
        v = [x[1] for x in sr if a <= x[0] <= b+2]
        p[k+'_mana_start'] = at(sr, a-0.5); p[k+'_mana_low'] = min(v) if v else at(sr, a); p[k+'_mana_end'] = at(sr, b+2)
    d = max(p['dur_s'], 1)
    p['group_dps'] = round(p['group_dmg']/d); p['a_dps'] = round(p['a_dmg']/d); p['a_wand_s'] = p.pop('a_shots')
    p['enemy_count'] = sum(p['enemies'].values())
    p['enemies'] = ', '.join(f'{n} ×{c}' if c > 1 else n for n, c in p['enemies'].most_common())
    p['note'] = 'No damage from him this pull' if p['a_dmg'] == 0 else ''
    rows.append(p)
details = [dict(pull=n, who=w, kind=k, spell=s, amount=v[0], casts=v[1]) for (n, w, k, s), v in sorted(det.items())]
mana = []; x = T0; end = segs[-1][1]+5
while x <= end: mana.append(dict(t_s=round(x-T0), haller=at(MS['h'], x), aeneran=at(MS['a'], x))); x += 3
meta = [dict(label='build_run_data.py', value=SELF, type='code', lang='python'), dict(label='Input', value=os.path.basename(LOG)),
        dict(label='Party', value=', '.join(f'{k}: {v.split("-")[0]}' for k, v in NAMES.items()))]
json.dump(dict(rows=rows, meta=meta), open(f'{OUT}/pulls.json', 'w'))
json.dump(dict(rows=details, meta=meta), open(f'{OUT}/details.json', 'w'))
json.dump(dict(rows=mana, meta=meta), open(f'{OUT}/mana.json', 'w'))
print(len(rows), 'pulls', len(details), 'detail rows', len(mana), 'mana samples')
# Aeneran per-event data: each damage hit, how long each DoT / Mind Flay lasted, and his mana, timed from each pull's start
def grp(nm): return nm if nm in ('Auto Shot','Aimed Shot','Multi-Shot','Arcane Shot') else 'Other'
hits = []; spans = []; open_ = {}; amana = []
for t, r in ev:
    e = r[0]
    if r[1] == AEN and e in ('SPELL_AURA_APPLIED','SPELL_AURA_REFRESH','SPELL_AURA_REMOVED') and r[10] in ('Serpent Sting',) and r[5].startswith('Creature'):
        k = (r[10], r[5])
        if e == 'SPELL_AURA_APPLIED' and k not in open_: open_[k] = (t, r[6])
        elif e == 'SPELL_AURA_REMOVED' and k in open_:
            t0, tgt = open_.pop(k); i = seg(t0)
            if i is not None:
                a = segs[i][0]; spans.append(dict(pull=i+1, spell=r[10], group=grp(r[10]), target=tgt, start=round(t0-a, 1), end=round(min(t, segs[i][1]+3)-a, 1), secs=round(t-t0, 1), _k=k, _t0=t0, _t1=t))
    if r[1] == AEN and e in DMG and r[5].startswith('Creature'):
        i = seg(t); v = dmg(r)
        if i is None or not v: continue
        nm = 'Auto Shot' if e == 'RANGE_DAMAGE' else 'Melee' if e == 'SWING_DAMAGE' else r[10]
        hits.append(dict(pull=i+1, t=round(t-segs[i][0], 1), spell=nm, group=grp(nm), amount=v[0]-v[1], tick=e == 'SPELL_PERIODIC_DAMAGE', target=r[6]))
# each span's ticks: same spell on the same mob between applied and removed
tk = collections.defaultdict(list)
for t, r in ev:
    if r[1] == AEN and r[0] == 'SPELL_PERIODIC_DAMAGE':
        v = dmg(r)
        if v: tk[(r[10], r[5])].append((t, v[0]-v[1]))
for sp in spans:
    k, t0, t1 = sp.pop('_k'), sp.pop('_t0'), sp.pop('_t1')
    am = [x for tt, x in tk[k] if t0 <= tt <= t1+0.5]
    sp['ticks'] = len(am); sp['damage'] = sum(am); sp['avg_tick'] = round(sum(am)/len(am)) if am else 0
for i, (a, b) in enumerate(segs):
    last = None
    for t, pw, mx in MS['a']:
        if a-1 <= t <= b+3:
            ts = round(t-a)
            if ts != last: amana.append(dict(pull=i+1, t=ts, mana=pw)); last = ts
json.dump(dict(rows=hits, meta=meta), open(f'{OUT}/aen_hits.json', 'w'))
json.dump(dict(rows=spans, meta=meta), open(f'{OUT}/aen_spans.json', 'w'))
json.dump(dict(rows=amana, meta=meta), open(f'{OUT}/aen_mana.json', 'w'))
print(len(hits), 'hits', len(spans), 'spans', len(amana), 'mana points')
# Aeneran's casts: one row each time a spell or wand shot starts (cast start for spells with a cast time), with its mana cost
casts = []; pend = {}
for t, r in ev:
    if r[1] != AEN: continue
    if r[0] == 'SPELL_CAST_START': pend[r[10]] = t
    elif r[0] == 'SPELL_CAST_SUCCESS':
        t0 = pend.pop(r[10], None); t0 = t0 if t0 is not None and t-t0 < 4 else t
        i = seg(t0) if seg(t0) is not None else seg(t)
        if i is None: continue
        a = adv(r); nm = r[10]
        casts.append(dict(pull=i+1, t=round(t0-segs[i][0], 1), spell=nm, group=grp(nm), target=r[6] if r[6] not in ('', 'nil') else '', cost=a['cost'] if a else 0))
json.dump(dict(rows=casts, meta=meta), open(f'{OUT}/aen_casts.json', 'w'))
print(len(casts), 'casts')
