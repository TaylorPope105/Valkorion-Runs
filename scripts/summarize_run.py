# Writes data/runs/<id>/summary.json: the headline numbers for each character in one run,
# used by the "Compared with last run" card. Reads only the run's own data files.
# Usage: python3 scripts/summarize_run.py data/runs/<id> [logs/<log>.txt]
# The log (or the run's 'log' in data/runs.json) is read for Haller's own damage.
import json, sys, os, csv, io, collections
R = sys.argv[1]
def rows(c, f):
    p = os.path.join(R, c, f + '.json')
    return json.load(open(p))['rows'] if os.path.exists(p) else []
def meta(c, imp):
    return next((r for r in rows(c, 'ex_meta' if c != 'haller' else 'hx_meta') if r['imp'] == imp), {})
def haller_damage(log):
    """Haller's own damage from the combat log: total, wand, Shadow Word: Pain, and Pain casts."""
    dmg = collections.Counter(); casts = collections.Counter()
    for line in open(log, encoding='utf-8', errors='ignore'):
        if 'Haller-Valkorion' not in line or '  ' not in line: continue
        r = next(csv.reader(io.StringIO(line.split('  ', 1)[1].strip())))
        if len(r) < 3 or 'Haller-Valkorion' not in r[2]: continue
        if r[0] in ('SPELL_DAMAGE', 'SPELL_PERIODIC_DAMAGE', 'RANGE_DAMAGE'):
            try: dmg[r[10]] += int(r[31])
            except (ValueError, IndexError): pass
        elif r[0] == 'SPELL_CAST_SUCCESS': casts[r[10]] += 1
    return dict(damage=sum(dmg.values()), wand_dmg=dmg['Shoot'], swp_dmg=dmg['Shadow Word: Pain'], swp_casts=casts['Shadow Word: Pain'])
out = {}
# Haller
hp = rows('haller', 'h_pulls'); hd = rows('haller', 'h_details')
if hp:
    heal = sum(p['healing'] for p in hp); over = sum(p['overheal'] for p in hp); secs = sum(p['dur_s'] for p in hp)
    sp = lambda s, f: sum(r[f] for r in hd if r['spell'] == s)
    out['haller'] = dict(
        healing=heal, hps=round(heal / secs, 1), over_pct=round(100 * over / (heal + over), 1),
        mana_spent=sum(p['mana_spent'] for p in hp), mana_low=min(p['mana_low'] for p in hp),
        renew_waste=meta('haller', 'renew').get('run_saved', 0), shield_waste=meta('haller', 'shield').get('run_saved', 0),
        plague_mana=sp('Devouring Plague', 'mana'), dispels=sp('Dispel Magic', 'casts'), combat_s=secs)
    log = sys.argv[2] if len(sys.argv) > 2 else None
    if not log:
        rid = os.path.basename(os.path.normpath(R))
        rr = os.path.join(os.path.dirname(os.path.normpath(R)), '..', 'runs.json')
        if os.path.exists(rr): log = next((x.get('log') for x in json.load(open(rr)) if x['id'] == rid), None)
    if log and os.path.exists(log):
        hd2 = haller_damage(log); hd2['dps'] = round(hd2['damage'] / secs, 1); out['haller'].update(hd2)
def dps_summary(c):
    p = rows(c, 'pulls'); casts = rows(c, 'aen_casts'); hits = rows(c, 'aggro_hits'); hc = rows(c, 'healer_cost')
    if not p: return None
    act = [x for x in p if x['a_dmg'] > 0]; dmg = sum(x['a_dmg'] for x in act); secs = sum(x['dur_s'] for x in act)
    n = lambda s: sum(1 for x in casts if x['spell'] == s)
    return dict(damage=dmg, dps=round(dmg / secs, 1) if secs else 0, combat_s=secs, pulls=len(act),
                melee_hits=sum(1 for h in hits if h.get('melee') in (True, 'true')), taken=sum(h['amount'] for h in hits),
                healer_mana=sum(r['mana'] for r in hc), mana_low=min(x['a_mana_low'] for x in act) if act else 0, _n=n)
a = dps_summary('aeneran')
if a:
    n = a.pop('_n')
    a.update(wand_shots=n('Wand'), flay_casts=n('Mind Flay'), plague_casts=n('Devouring Plague'), fade_casts=n('Fade'),
             flay_gain_left=meta('aeneran', 'flay').get('run_gain', 0))
    out['aeneran'] = a
m = dps_summary('moray')
if m:
    n = m.pop('_n'); im = meta('moray', 'immune')
    m.update(immune_casts=im.get('imm_casts', 0), immune_mana=im.get('imm_mana', 0), autoshot_gain_left=meta('moray', 'autoshot').get('run_gain', 0),
             low_start_pulls=meta('moray', 'drink').get('pulls_affected', 0), multishot_casts=n('Multi-Shot'), disengage_casts=n('Disengage'))
    out['moray'] = m
json.dump(out, open(os.path.join(R, 'summary.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
