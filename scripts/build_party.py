# Party view for one run: everyone's damage and healing, the party's totals, how big the dungeon was and how long it took.
# Usage: python3 scripts/build_party.py logs/<log>.txt data/runs/<id>
# Writes data/runs/<id>/party_view.json. Pulls are split the same way as the other builders (player-vs-creature
# damage, no gap over 8 s, at least 4 s long). Pet damage is credited to its owner as "<name>'s pet".
import csv, io, json, os, sys, collections
from datetime import datetime

LOG, RUN = sys.argv[1], sys.argv[2]
def ts(s): return datetime.strptime(s.split('-')[0].strip(), '%m/%d/%Y %H:%M:%S.%f').timestamp()
DMG = ('SWING_DAMAGE', 'SPELL_DAMAGE', 'SPELL_PERIODIC_DAMAGE', 'RANGE_DAMAGE', 'DAMAGE_SHIELD')
HEAL = ('SPELL_HEAL', 'SPELL_PERIODIC_HEAL')
ev = []
for line in open(LOG, encoding='utf-8', errors='ignore'):
    if '  ' not in line: continue
    a, b = line.rstrip('\n').split('  ', 1)
    try: ev.append((ts(a), next(csv.reader(io.StringIO(b)))))
    except Exception: pass
short = lambda n: n.split('-')[0]
owner = {}
for t, r in ev:  # pets: from summons, and from the advanced block's owner field
    if r[0] == 'SPELL_SUMMON' and r[1].startswith('Player'): owner[r[5]] = r[2]
    s = 9 if r[0].startswith('SWING_') else 12 if r[0].startswith(('SPELL_', 'RANGE_')) else None
    if s and len(r) > s+1 and r[s].startswith(('Pet-', 'Creature-')) and r[s+1].startswith('Player-'):
        owner.setdefault(r[s], r[s+1])
pname = {}
for t, r in ev:
    if len(r) > 2 and r[1].startswith('Player-'): pname[r[1]] = r[2]
for k, v in list(owner.items()):
    if v.startswith('Player-'): owner[k] = pname.get(v, v)
act = sorted(t for t, r in ev if r[0] in DMG and len(r) > 5 and ((r[1].startswith(('Player', 'Pet')) and r[5].startswith('Creature')) or (r[1].startswith('Creature') and r[5].startswith('Player'))))
segs = []; st = last = act[0]
for t in act[1:]:
    if t-last > 8: segs.append((st, last)); st = t
    last = t
segs.append((st, last)); segs = [s for s in segs if s[1]-s[0] >= 4]
combat = sum(b-a for a, b in segs)
dmg, heal, over, deaths, killed = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
maxhp, enc = {}, {}
for t, r in ev:
    e = r[0]
    if e == 'ENCOUNTER_START': enc[r[2]] = dict(name=r[2], start=t, end=None, kill=None)
    elif e == 'ENCOUNTER_END' and r[2] in enc: enc[r[2]].update(end=t, kill=(r[5] == '1') if len(r) > 5 else None)
    if len(r) < 7: continue
    if e == 'UNIT_DIED':
        if r[5].startswith('Creature'): killed[r[6]] += 1
        elif r[5].startswith('Player'): deaths[short(r[6])] += 1
        continue
    s = 9 if e.startswith('SWING_') else 12
    if e in DMG and r[5].startswith('Creature'):
        try: amt = int(r[s+19]); ov = max(0, int(r[s+21]))
        except (ValueError, IndexError): continue
        who = short(r[2]) if r[1].startswith('Player') else (short(owner[r[1]]) + "'s pet" if r[1] in owner else None)
        if who: dmg[who] += amt - ov
        if len(r) > s+3 and r[s] == r[5]:
            try: maxhp[r[5]] = int(r[s+3])
            except ValueError: pass
    elif e in HEAL and r[1].startswith('Player'):
        try: h = int(r[s+19]); o = int(r[s+21]) if r[s+21].isdigit() else 0
        except (ValueError, IndexError): continue
        heal[short(r[2])] += h - o; over[short(r[2])] += o
tot = sum(dmg.values())
# healing from anyone other than the main healer, split into emergency (someone had to step in) and built-in (class
# abilities that heal as a side effect). A run where the healer's numbers look good but others drank potions is a miss.
BUILTIN = {'Vampiric Embrace', 'Devouring Plague', 'Victory Rush', 'Regrowth', 'Rejuvenation', 'Lifebloom', 'Bloodthirst', 'Drain Life',
           'Siphon Life', 'Death Coil', 'Judgement of Light', 'Seal of Light', 'Spirit Tap', 'Mend Pet', 'Healing Stream'}
EMERG_HINT = ('Potion', 'Healthstone', 'First Aid', 'Bandage', 'Lay on Hands', 'Holy Light', 'Flash of Light', 'Heal', 'Flash Heal', 'Lesser Heal',
              'Renew', 'Healing Touch', 'Healing Wave', 'Lesser Healing Wave', 'Divine', 'Elixir', 'Rune')
by_src = collections.Counter(); cnt = collections.Counter()
for t, r in ev:
    if r[0] in HEAL and len(r) > 33 and r[1].startswith('Player') and r[5].startswith('Player'):
        try: h = int(r[31]) - (int(r[33]) if r[33].isdigit() else 0)
        except (ValueError, IndexError): continue
        by_src[(short(r[2]), r[10])] += h; cnt[(short(r[2]), r[10])] += 1
main_healer = max(heal, key=heal.get) if heal else None
others = [dict(name=w, spell=sp, amount=v, casts=cnt[(w, sp)], kind=('builtin' if sp in BUILTIN else 'emergency' if any(x in sp for x in EMERG_HINT) else 'builtin'))
          for (w, sp), v in by_src.most_common() if w != main_healer and v > 0]
heal_total = sum(heal.values())
emergency = sum(o['amount'] for o in others if o['kind'] == 'emergency'); builtin = sum(o['amount'] for o in others if o['kind'] == 'builtin')
# who started on mobs other than the tank (the player who took the most melee swings)
import bisect
swung = collections.Counter(r[5] for t, r in ev if r[0] in ('SWING_DAMAGE', 'SWING_MISSED') and len(r) > 6 and r[1].startswith('Creature') and r[5].startswith('Player'))
TANK = swung.most_common(1)[0][0] if swung else None
tank_act = sorted(t for t, r in ev if len(r) > 6 and r[1] == TANK and r[5].startswith('Creature') and r[0] in ('SWING_DAMAGE', 'SPELL_DAMAGE', 'SPELL_CAST_SUCCESS', 'SWING_MISSED', 'SPELL_MISSED', 'SPELL_AURA_APPLIED'))
first = {}
for t, r in ev:
    if len(r) < 7: continue
    if r[5].startswith('Creature') and r[1].startswith(('Player', 'Pet')) and (r[0] in DMG or r[0] in ('SWING_MISSED', 'SPELL_MISSED', 'RANGE_MISSED', 'SPELL_CAST_SUCCESS', 'SPELL_AURA_APPLIED')):
        if r[5] not in first: first[r[5]] = (t, r[1], r[10] if len(r) > 10 and not r[0].startswith('SWING') else 'Melee')
    elif r[1].startswith('Creature') and r[5].startswith('Player') and ('_DAMAGE' in r[0] or '_MISSED' in r[0]):
        first.setdefault(r[1], (t, 'mob', ''))
def tank_busy(t):
    k = bisect.bisect_left(tank_act, t - 6); return k < len(tank_act) and tank_act[k] <= t
op = collections.defaultdict(lambda: dict(opened=0, added=0, spells=collections.Counter()))
for g, (t, who, spell) in first.items():
    if who in ('mob', TANK): continue
    nm = short(owner[who]) + "'s pet" if who in owner else short(pname.get(who, who))
    o = op[nm]; o['opened' if not tank_busy(t) else 'added'] += 1; o['spells'][spell] += 1
starters = sorted([dict(name=k, opened=v['opened'], added=v['added'], spells=[s for s, _ in v['spells'].most_common(2)]) for k, v in op.items()], key=lambda x: -(x['opened'] + x['added']))
players = sorted(set(list(dmg) + list(heal)), key=lambda k: -(dmg[k] + heal[k]))
rows = [dict(name=k, damage=dmg[k], dps=round(dmg[k] / combat, 1), share=round(100 * dmg[k] / tot, 1) if tot else 0,
             healing=heal[k], hps=round(heal[k] / combat, 1), pet=k.endswith("'s pet")) for k in players if dmg[k] or heal[k] > 500]
bosses = [dict(name=v['name'], secs=round(v['end'] - v['start']) if v['end'] else None, kill=v['kill']) for v in sorted(enc.values(), key=lambda v: v['start'])]
out = dict(start_to_finish_min=round((ev[-1][0] - ev[0][0]) / 60), combat_min=round(combat / 60, 1), pulls=len(segs),
           mobs_killed=sum(killed.values()), enemy_health=sum(maxhp.values()), party_damage=tot, party_dps=round(tot / combat, 1),
           party_healing=sum(heal.values()), deaths=dict(deaths), bosses=bosses, players=rows,
           most_killed=[dict(name=n, count=c) for n, c in killed.most_common(5)],
           main_healer=main_healer, other_healing=dict(emergency=emergency, builtin=builtin, emergency_pct=round(100 * emergency / max(heal_total, 1), 1), builtin_pct=round(100 * builtin / max(heal_total, 1), 1), sources=others[:12]),
           tank=short(pname.get(TANK, TANK or '')), tank_opened=sum(1 for g, (t, w, sp) in first.items() if w == TANK), starters=starters)
json.dump(out, open(os.path.join(RUN, 'party_view.json'), 'w'), indent=1)
sp = os.path.join(RUN, 'summary.json')
if main_healer and os.path.exists(sp):
    S = json.load(open(sp)); key = main_healer.lower()
    if key in S:
        S[key].update(others_emergency_heal=emergency, others_emergency_pct=round(100 * emergency / max(heal_total, 1), 1)); json.dump(S, open(sp, 'w'), indent=1)
print(os.path.basename(RUN), out['combat_min'], 'min fighting,', out['party_dps'], 'party dps,', out['mobs_killed'], 'kills,', f"{out['enemy_health']:,} enemy hp;",
      ', '.join(f"{p['name']} {p['dps']}" for p in rows if p['damage']))
