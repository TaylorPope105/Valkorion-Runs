# Builds the Aggro view data: every hit Aeneran took (melee means the mob was attacking him), his health, and when he opened.
# Runs build_run_data.py first (same folder) for the parsed log.
import sys, os, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, 'build_run_data.py')).read())
SELF3 = open(os.path.abspath(__file__)).read()
taken, health = [], []
for t, r in ev:
    i = seg(t)
    if i is None: continue
    a = adv(r)
    if r[0] in DMG and r[5] == AEN and r[1].startswith('Creature'):
        v = dmg(r)
        if v:
            melee = r[0] == 'SWING_DAMAGE'
            taken.append(dict(pull=i+1, t=round(t-segs[i][0], 1), mob=r[2], unit=r[1][-6:], spell='Melee' if melee else r[10], amount=v[0], melee=melee))
    if a and a['guid'] == AEN and a['maxhp'] > 0:
        try: hp = int(r[12+2] if r[0].startswith(('SPELL_', 'RANGE_')) else r[9+2])
        except ValueError: continue
        health.append(dict(pull=i+1, t=round(t-segs[i][0], 1), hp=hp, max=a['maxhp']))
# thin health to one point per 0.5 s per pull
th, last = [], {}
for h in health:
    k = (h['pull'], round(h['t']*2)/2)
    if last.get(h['pull']) != k[1]: th.append(dict(pull=h['pull'], t=k[1], hp=h['hp'], max=h['max'])); last[h['pull']] = k[1]
opens = []
for p in P:
    c = [x for x in casts if x['pull'] == p['n'] and x['spell'] != 'Wand']
    tank = [ (t - segs[p['n']-1][0]) for t, r in ev if r[0] in DMG and r[1] == TANK and segs[p['n']-1][0]-1 <= t <= segs[p['n']-1][1]]
    opens.append(dict(pull=p['n'], first_cast=c[0]['t'] if c else None, first_spell=c[0]['spell'] if c else '', tank_first_hit=round(min(tank), 1) if tank else None))
meta3 = [dict(label='build_aggro.py', value=SELF3, type='code', lang='python'), dict(label='build_run_data.py', value=SELF, type='code', lang='python'), dict(label='Input', value=os.path.basename(LOG)),
         dict(label='Note', value='The log has no threat values. A mob hitting him in melee means it was attacking him; spell damage only means he was in range.')]
# Haller's casts on Aeneran, and what each heal / shield did on him
hcasts, hcost = [], collections.defaultdict(lambda: dict(casts=0, mana=0, healed=0, overheal=0, absorbed=0))
for t, r in ev:
    i = seg(t)
    if i is None or len(r) < 11: continue
    if r[0] == 'SPELL_CAST_SUCCESS' and r[1] == HAL and r[5] == AEN:
        a = adv(r); c = a['cost'] if a else 0
        hcasts.append(dict(pull=i+1, t=round(t-segs[i][0], 1), spell=r[10], cost=c))
        k = hcost[(i+1, r[10])]; k['casts'] += 1; k['mana'] += c
    if r[0] in ('SPELL_HEAL', 'SPELL_PERIODIC_HEAL') and r[1] == HAL and r[5] == AEN:
        a = adv(r); s_ = a['suf']; k = hcost[(i+1, r[10])]; k['healed'] += int(r[s_])-int(r[s_+2]); k['overheal'] += int(r[s_+2])
    if r[0] == 'SPELL_ABSORBED' and HAL in r and AEN in r and 'Power Word: Shield' in r:
        j = r.index('Power Word: Shield'); hcost[(i+1, 'Power Word: Shield')]['absorbed'] += int(r[j+2])
hcost_rows = [dict(pull=n, spell=sp, **v) for (n, sp), v in sorted(hcost.items())]
json.dump(dict(rows=hcasts, meta=meta3), open(f'{OUT}/healer_casts.json', 'w'))
json.dump(dict(rows=hcost_rows, meta=meta3), open(f'{OUT}/healer_cost.json', 'w'))
print(len(hcasts), 'healer casts on him', sum(x['mana'] for x in hcost_rows), 'mana')
json.dump(dict(rows=taken, meta=meta3), open(f'{OUT}/aggro_hits.json', 'w'))
json.dump(dict(rows=th, meta=meta3), open(f'{OUT}/aggro_health.json', 'w'))
json.dump(dict(rows=opens, meta=meta3), open(f'{OUT}/aggro_opens.json', 'w'))
print(len(taken), 'hits taken', len(th), 'health points')
print([o for o in opens if o['pull'] in (2, 15, 17)])
print(th[:3])
