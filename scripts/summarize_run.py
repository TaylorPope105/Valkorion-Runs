# Writes data/runs/<id>/summary.json: the headline numbers for each character in one run,
# used by the "Compared with last run" card. Reads only the run's own data files.
# Usage: python3 scripts/summarize_run.py data/runs/<id>
import json, sys, os
R = sys.argv[1]
def rows(c, f):
    p = os.path.join(R, c, f + '.json')
    return json.load(open(p))['rows'] if os.path.exists(p) else []
def meta(c, imp):
    return next((r for r in rows(c, 'ex_meta' if c != 'haller' else 'hx_meta') if r['imp'] == imp), {})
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
