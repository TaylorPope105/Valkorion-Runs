# Tank run data for one character (default Zadkiel), from one combat log.
# Usage: python3 scripts/tank/build_tank.py <log> <out dir> [Name-Realm-Normal-US]
# Writes pulls.json, hits.json (every swing/spell at him, landed or avoided), casts.json, state.json (his health
# and mana over time), loose.json (mob hits on anyone else), done.json (his damage by spell per pull), and adds a
# 'zadkiel' block to the run's summary.json. Pulls are split the same way as the other builders: player-vs-creature
# damage with no gap over 8 s, at least 4 s long; boss pulls come from ENCOUNTER_START.
import csv, io, json, os, sys, collections, bisect
from datetime import datetime

LOG, OUT = sys.argv[1], sys.argv[2]
ME = sys.argv[3] if len(sys.argv) > 3 else 'Zadkiel-Valkorion-Normal-US'
os.makedirs(OUT, exist_ok=True)
def ts(s): return datetime.strptime(s.split('-')[0].strip(), '%m/%d/%Y %H:%M:%S.%f').timestamp()
ev = []
for line in open(LOG, encoding='utf-8', errors='ignore'):
    if '  ' not in line: continue
    a, b = line.rstrip('\n').split('  ', 1)
    try: ev.append((ts(a), next(csv.reader(io.StringIO(b)))))
    except Exception: pass
GUID = next(r[1] for t, r in ev if len(r) > 2 and r[2] == ME)
NAME = ME.split('-')[0]
DMG = ('SWING_DAMAGE', 'SPELL_DAMAGE', 'SPELL_PERIODIC_DAMAGE', 'RANGE_DAMAGE')
MISS = ('SWING_MISSED', 'SPELL_MISSED', 'RANGE_MISSED')
def suf(r): return 9 if r[0].startswith('SWING_') else 12
def adv(r):
    s = suf(r)
    if len(r) < s+19 or r[s] in ('0000000000000000', ''): return None
    try: return dict(guid=r[s], hp=int(r[s+2]), maxhp=int(r[s+3]), pw=int(r[s+11]), maxpw=int(r[s+12]))
    except ValueError: return None
def amount(r):
    try: return int(r[suf(r)+19]), max(0, int(r[suf(r)+21]))
    except (ValueError, IndexError): return 0, 0
player = lambda g: g.startswith('Player-')
creature = lambda g: g.startswith(('Creature-', 'Vehicle-'))
# pulls
act = sorted(t for t, r in ev if r[0] in DMG and len(r) > 5 and ((player(r[1]) and creature(r[5])) or (creature(r[1]) and player(r[5]))))
segs = []; st = last = act[0]
for t in act[1:]:
    if t-last > 8: segs.append((st, last)); st = t
    last = t
segs.append((st, last)); segs = [s for s in segs if s[1]-s[0] >= 4]
T0 = segs[0][0]
starts = [a for a, b in segs]
def seg(t):
    i = bisect.bisect_right(starts, t+0.5)-1
    return i if i >= 0 and t <= segs[i][1]+0.5 else None
P = [dict(n=i+1, start_s=round(a-T0), dur_s=round(b-a), label='Trash', boss=False, enemies=collections.Counter(),
          taken=0, taken_melee=0, taken_spell=0, absorbed=0, swings=0, avoided=0, dodge=0, parry=0, miss=0, block=0, crits_on_me=0,
          done=0, heal_in=0, overheal_in=0, mana_start=None, mana_low=None, hp_low_pct=100, loose_hits=0, loose_dmg=0, first_hit_s=None, first_cast_s=None, melee_orig=0, melee_after=0, blocked=0)
     for i, (a, b) in enumerate(segs)]
for t, r in ev:
    if r[0] == 'ENCOUNTER_START':
        i = seg(t+2)
        if i is not None: P[i]['label'] = r[2]; P[i]['boss'] = True
hits, casts, state, loose, done = [], [], [], [], collections.Counter()
pos = collections.defaultdict(list)  # unit guid -> [(t, x, y, facing)] from the advanced block
first_actor, on_me_at, i_hit_at = {}, {}, {}   # per mob guid (per pull): 'zadkiel' / 'player' / 'mob'; first time it attacked him; first time he hit it
AOE_EV = ('SPELL_DAMAGE', 'SPELL_PERIODIC_DAMAGE', 'SPELL_MISSED', 'SPELL_PERIODIC_MISSED')
seenmob = set()
for t, r in ev:
    i = seg(t)
    a = adv(r) if (r[0].startswith(('SWING_', 'SPELL_', 'RANGE_')) and len(r) > 20) else None
    if a:
        try: pos[a['guid']].append((t, float(r[suf(r)+14]), float(r[suf(r)+15]), float(r[suf(r)+17])))
        except (ValueError, IndexError): pass
    if a and a['guid'] == GUID and a['maxhp'] > 0:  # his own state comes with his own events
        state.append(dict(pull=(i+1 if i is not None else 0), t=round(t-(segs[i][0] if i is not None else T0), 1), hp=a['hp'], maxhp=a['maxhp'], mana=a['pw'], maxmana=a['maxpw'], abs_t=round(t-T0, 1)))
    if i is None: continue
    p = P[i]; rel = round(t-segs[i][0], 1)
    if len(r) > 6:
        ev_kind = r[0]
        hostile_act = ev_kind in DMG or ev_kind in MISS or ev_kind in ('SPELL_CAST_SUCCESS', 'SPELL_AURA_APPLIED')
        if hostile_act and creature(r[5]) and (player(r[1]) or r[1].startswith('Pet-')) and r[1] != r[5]:
            first_actor.setdefault((i, r[5]), 'zadkiel' if r[1] == GUID else 'player')
            if r[1] == GUID and (ev_kind in DMG or ev_kind in MISS): i_hit_at.setdefault((i, r[5]), t)
        if (ev_kind in DMG or ev_kind in MISS) and creature(r[1]) and player(r[5]):
            first_actor.setdefault((i, r[1]), 'mob')
            if r[5] == GUID: on_me_at.setdefault((i, r[1]), t)
    if len(r) > 5 and creature(r[1]) and player(r[5]):
        mob = r[2]
        if (r[1]) not in seenmob: seenmob.add(r[1]); p['enemies'][mob] += 1
        if r[5] == GUID:
            if r[0] in DMG:
                amt, over = amount(r); kind = 'melee' if r[0] == 'SWING_DAMAGE' else 'spell'
                crit = len(r) > suf(r)+26 and r[suf(r)+26] == '1'
                try: p['absorbed'] += int(r[suf(r)+25])
                except (ValueError, IndexError): pass
                p['taken'] += amt; p['taken_' + kind] += amt; p['swings'] += kind == 'melee'; p['crits_on_me'] += crit
                def num(x):
                    try: return int(x)
                    except (ValueError, TypeError): return 0
                orig = num(r[suf(r)+20]); blk = num(r[suf(r)+24]); absd = num(r[suf(r)+25])
                if kind == 'melee' and orig > 0: p['melee_orig'] += orig; p['melee_after'] += amt + absd + blk; p['blocked'] += blk
                hits.append(dict(pull=i+1, t=rel, amount=amt, mob=mob, kind=kind, result='crit' if crit else 'hit', spell=r[10] if kind == 'spell' else 'Melee', guid=r[1], _abs=t, blocked=blk))
                if p['first_hit_s'] is None: p['first_hit_s'] = rel
            elif r[0] in MISS:
                mt = r[9] if r[0] == 'SWING_MISSED' else r[12]
                if mt == 'ABSORB':
                    try: p['absorbed'] += int(r[-1] if r[-1] not in ('nil', '') else r[-2])
                    except ValueError: pass
                    continue
                p['avoided'] += 1; p['swings'] += r[0] == 'SWING_MISSED'
                if mt.lower() in ('dodge', 'parry', 'miss', 'block'): p[mt.lower()] += 1
                hits.append(dict(pull=i+1, t=rel, amount=0, mob=mob, kind='melee' if r[0] == 'SWING_MISSED' else 'spell', result=mt.lower(), spell=r[10] if r[0] != 'SWING_MISSED' else 'Melee', guid=r[1], _abs=t, blocked=0))
        elif r[0] in DMG:
            amt, over = amount(r); who = r[6].split('-')[0]
            p['loose_hits'] += 1; p['loose_dmg'] += amt
            loose.append(dict(pull=i+1, t=rel, who=who, mob=mob, amount=amt, guid=r[1], spell=('Melee' if r[0] == 'SWING_DAMAGE' else r[10]), _abs=t))
    if r[1] == GUID:
        if r[0] in DMG and creature(r[5]):
            amt, over = amount(r); p['done'] += amt; done[(i+1, 'Melee' if r[0] == 'SWING_DAMAGE' else r[10])] += amt
        elif r[0] == 'SPELL_CAST_SUCCESS':
            casts.append(dict(pull=i+1, t=rel, spell=r[10]))
            if p['first_cast_s'] is None: p['first_cast_s'] = rel
    if r[5:6] == [GUID] and r[0] in ('SPELL_HEAL', 'SPELL_PERIODIC_HEAL'):
        try: s = suf(r); p['heal_in'] += int(r[s+19]) - int(r[s+21]); p['overheal_in'] += int(r[s+21])
        except (ValueError, IndexError): pass
# area damage: one spell from one mob landing on 2+ of the group (him included) within 1 s
spell_hits = collections.defaultdict(list)
for t, r in ev:
    if r[0] in AOE_EV and len(r) > 10 and creature(r[1]) and player(r[5]): spell_hits[(r[1], r[10])].append((t, r[5]))
def is_aoe(g, spell, t):
    if spell == 'Melee': return False
    near = {d for (tt, d) in spell_hits.get((g, spell), []) if abs(tt - t) <= 1.0}
    return len(near) >= 2
CAT = ['aoe', 'turned', 'mob_first', 'player_first']
for L in loose:
    i = L['pull'] - 1; key = (i, L['guid'])
    if is_aoe(L['guid'], L['spell'], L['_abs']): c = 'aoe'
    elif (key in on_me_at and on_me_at[key] < L['_abs']) or first_actor.get(key) == 'zadkiel' or (key in i_hit_at and i_hit_at[key] < L['_abs']): c = 'turned'
    elif first_actor.get(key) == 'player': c = 'player_first'
    else: c = 'mob_first'
    L['cause'] = c
for p in P:
    for c in CAT: p['loose_' + c] = sum(L['amount'] for L in loose if L['pull'] == p['n'] and L['cause'] == c)
    p['mob_dmg'] = p['taken'] + p['loose_dmg']
    p['armor_pct'] = round(100 * (1 - p['melee_after'] / p['melee_orig']), 1) if p['melee_orig'] else None
# facing: was each swing at him from in front (he can dodge, parry, block) or from behind (he can't)?
import math
for g in pos: pos[g].sort()
def near(g, t, w=1.5):
    Lp = pos.get(g)
    if not Lp: return None
    k = bisect.bisect_left(Lp, (t,)); best = None
    for j in (k-1, k):
        if 0 <= j < len(Lp) and abs(Lp[j][0]-t) <= w and (best is None or abs(Lp[j][0]-t) < abs(best[0]-t)): best = Lp[j]
    return best
for h in hits:
    h['side'] = None
    if h['kind'] != 'melee' or 'guid' not in h: continue
    zp, mp = near(GUID, h['_abs']), near(h['guid'], h['_abs'])
    if not zp or not mp or (mp[1] == zp[1] and mp[2] == zp[2]): continue
    ang = (math.atan2(mp[2]-zp[2], mp[1]-zp[1]) - zp[3] + math.pi) % (2*math.pi) - math.pi
    h['side'] = 'front' if abs(ang) <= math.pi/2 else 'back'
fr = [h for h in hits if h.get('side') == 'front']
rate_avoid = sum(1 for h in fr if h['result'] in ('dodge', 'parry')) / max(len(fr), 1)
rate_block = sum(1 for h in fr if h.get('blocked')) / max(len(fr), 1)
landed = [h['amount'] for h in hits if h['kind'] == 'melee' and h['amount'] > 0]; avg_hit = sum(landed) / max(len(landed), 1)
blk = [h['blocked'] for h in hits if h.get('blocked')]; avg_blk = sum(blk) / max(len(blk), 1)
for p in P:
    hs = [h for h in hits if h['pull'] == p['n'] and h['kind'] == 'melee']
    p['front_swings'] = sum(1 for h in hs if h['side'] == 'front'); p['back_swings'] = sum(1 for h in hs if h['side'] == 'back')
    p['back_lost'] = round(p['back_swings'] * (rate_avoid * avg_hit + rate_block * avg_blk))
FACING = dict(front_avoid_pct=round(100*rate_avoid, 1), front_block_pct=round(100*rate_block, 1), avg_hit=round(avg_hit), avg_block=round(avg_blk),
              back=dict(n=sum(1 for h in hits if h.get('side') == 'back'), parry=sum(1 for h in hits if h.get('side') == 'back' and h['result'] == 'parry'),
                        dodge=sum(1 for h in hits if h.get('side') == 'back' and h['result'] == 'dodge'), block=sum(1 for h in hits if h.get('side') == 'back' and h.get('blocked'))),
              front=dict(n=len(fr), parry=sum(1 for h in fr if h['result'] == 'parry'), dodge=sum(1 for h in fr if h['result'] == 'dodge'), block=sum(1 for h in fr if h.get('blocked'))))
for L in loose: L.pop('_abs', None); L.pop('guid', None)
for H in hits: H.pop('_abs', None); H.pop('guid', None)
# mana and lowest health per pull from his state
for p in P:
    st_p = [s for s in state if s['pull'] == p['n']]
    if st_p:
        p['mana_start'] = st_p[0]['mana']; p['mana_low'] = min(s['mana'] for s in st_p)
        p['hp_low_pct'] = round(100 * min(s['hp'] / s['maxhp'] for s in st_p))
    p['enemies'] = ', '.join(f'{n}×{c}' if c > 1 else n for n, c in p['enemies'].most_common())
    landed = p['swings'] - (p['dodge'] + p['parry'] + p['miss'])
    p['avoid_pct'] = round(100 * (p['dodge'] + p['parry'] + p['miss']) / p['swings'], 1) if p['swings'] else 0
    p['dtps'] = round(p['taken'] / max(p['dur_s'], 1), 1); p['dps'] = round(p['done'] / max(p['dur_s'], 1), 1)
    p['loose_pct'] = round(100 * p['loose_dmg'] / max(p['loose_dmg'] + p['taken'], 1), 1)
state = [s for s in state if s['pull']]  # only during pulls, keeps the file small
# thin state to one sample per 0.5 s per pull
thin, lastk = [], None
for s in state:
    k = (s['pull'], round(s['t'] * 2))
    if k != lastk: thin.append({k2: s[k2] for k2 in ('pull', 't', 'hp', 'maxhp', 'mana', 'maxmana')}); lastk = k
w = lambda name, rows, meta=None: json.dump(dict(meta=meta or {}, rows=rows), open(os.path.join(OUT, name), 'w'))
all_casts = collections.Counter(r[10] for t, r in ev if r[0] == 'SPELL_CAST_SUCCESS' and r[1] == GUID)
w('pulls.json', P, dict(who=NAME, log=os.path.basename(LOG), cast_counts=dict(all_casts), facing=FACING))
w('hits.json', hits); w('casts.json', casts); w('state.json', thin); w('loose.json', loose)
w('done.json', [dict(pull=k[0], spell=k[1], amount=v) for k, v in sorted(done.items())])
# summary block
secs = sum(p['dur_s'] for p in P); sw = sum(p['swings'] for p in P)
summ = dict(pulls=len(P), combat_s=secs, taken=sum(p['taken'] for p in P), dtps=round(sum(p['taken'] for p in P) / secs, 1),
            done=sum(p['done'] for p in P), dps=round(sum(p['done'] for p in P) / secs, 1),
            avoid_pct=round(100 * sum(p['dodge'] + p['parry'] + p['miss'] for p in P) / max(sw, 1), 1),
            loose_dmg=sum(p['loose_dmg'] for p in P), loose_pct=round(100 * sum(p['loose_dmg'] for p in P) / max(sum(p['loose_dmg'] + p['taken'] for p in P), 1), 1),
            heal_in=sum(p['heal_in'] for p in P), lowest_hp_pct=min(p['hp_low_pct'] for p in P),
            slow_pickups=sum(1 for p in P if p['first_hit_s'] is not None and p['first_hit_s'] > 3 and p['loose_hits'] > 0),
            on_me_pct=round(100 * sum(p['taken'] for p in P) / max(sum(p['mob_dmg'] for p in P), 1), 1),
            **{'loose_' + c: sum(p['loose_' + c] for p in P) for c in ['aoe', 'turned', 'mob_first', 'player_first']},
            armor_pct=round(100 * (1 - sum(p['melee_after'] for p in P) / max(sum(p['melee_orig'] for p in P), 1)), 1),
            dodge=sum(p['dodge'] for p in P), parry=sum(p['parry'] for p in P), miss=sum(p['miss'] for p in P), block_hits=sum(1 for h in hits if False),
            blocked=sum(p['blocked'] for p in P), swings=sw, spell_taken_pct=round(100 * sum(p['taken_spell'] for p in P) / max(sum(p['taken'] for p in P), 1), 1),
            crits_on_me=sum(p['crits_on_me'] for p in P),
            back_pct=round(100 * sum(p['back_swings'] for p in P) / max(sum(p['back_swings'] + p['front_swings'] for p in P), 1), 1), back_lost=sum(p['back_lost'] for p in P))
sp = os.path.join(os.path.dirname(os.path.normpath(OUT)), 'summary.json')
S = json.load(open(sp)) if os.path.exists(sp) else {}
S[NAME.lower()] = summ; json.dump(S, open(sp, 'w'), indent=1)
print(NAME, json.dumps(summ))
