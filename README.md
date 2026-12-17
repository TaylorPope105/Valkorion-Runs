# Valkorion — group runs and gear (WoW Forever)

A static site (GitHub Pages) for Haller, Aeneran and Moray: gear plans, and interactive breakdowns of every logged dungeon run. Pure HTML/CSS/JS; charts use d3 from a CDN. No server.

## Layout

| Path | What it is |
|---|---|
| `index.html` | Home: the three characters and the list of runs |
| `haller/gear.html` | Haller's interactive gear planner and healing simulator |
| `aeneran/gear.html`, `moray/gear.html` | Current gear, from `data/gear/<name>.json` |
| `<name>/runs.html` | Interactive run breakdowns. `?run=<id>` picks the run; default is the newest |
| `data/runs.json` | List of runs, newest first (id, date, dungeon, totals) |
| `data/runs/<run-id>/<name>/*.json` | The data behind each run page, `{rows, meta}` |
| `data/gear/*.json` | Current gear for Aeneran and Moray |
| `logs/` | The raw combat logs |
| `scripts/` | Python (standard library only) that turns a combat log into the run data. `scripts/hunter/` is the hunter version |
| `assets/` | Shared CSS, the nav bar, and `dash-shim.js`, which lets the run pages load their JSON files |

## Adding a run

One command runs every builder and adds the run to the top of `data/runs.json` (see the usage at the top of `scripts/add_run.py`):
```
python3 scripts/add_run.py --id 2026-12-16-1445-sm-gy --log logs/WoWCombatLog-121626_144529.txt --label "Dec 16, 2:45 pm" \
  --dungeon "Scarlet Monastery: Graveyard" --tank Malisfleure-Duparterre-Normal-US --other Angelic-Morningstar-Normal-US \
  --group "Malisfleure (warrior tank),Angelic (shadow priest),Haller (healer),Aeneran (shadow priest),Moray (hunter)"
```
A log holding several runs is split first at each run's re-entry (`ZONE_CHANGE` into the dungeon).

### The same steps by hand

1. Put the log in `logs/`.
2. If the tank or paladin changed, set them for this run (the others are fixed in `NAMES` in `scripts/build_run_data.py` and `scripts/hunter/build_run_data.py`):
   ```
   export VALK_PARTY='{"Tank":"Psyiick-Alts-Normal-US","Ret":"Battle-Ajnin-Normal-US"}'
   ```
3. Run each builder into a new folder `data/runs/<yyyy-mm-dd-dungeon>/<name>/`:
   ```
   python3 scripts/build_haller.py logs/<log>.txt data/runs/<id>/haller
   python3 scripts/build_examples.py logs/<log>.txt data/runs/<id>/aeneran
   python3 scripts/build_aggro.py    logs/<log>.txt data/runs/<id>/aeneran
   python3 scripts/build_priest_compare.py logs/<log>.txt data/runs/<id>/aeneran   # only writes a file when another shadow priest was there
   python3 scripts/hunter/build_hunter_examples.py logs/<log>.txt data/runs/<id>/moray
   python3 scripts/hunter/build_aggro.py           logs/<log>.txt data/runs/<id>/moray
   ```
   For Moray, rename the `who` value `Aeneran` → `Moray` in `details.json` and the `aeneran` column → `moray` in `mana.json` (the hunter scripts reuse the shadow priest's field names).
4. Write the run's summary (used for "Compared with the last run"):
   ```
   python3 scripts/summarize_run.py data/runs/<id> logs/<log>.txt
   ```
5. Add the run to the top of `data/runs.json` with its id, date, label, dungeon, group, pulls, minutes and the three totals from `summary.json`.

Notes:
- Max mana is read from each run's data, and Haller's party labels from `haller/party.json`.
- Each run page shows a "Compared with the last run" card (`assets/compare.js`), comparing `summary.json` with the next-older run in `data/runs.json`.
- Everything here is public, logs included.

## Gear plans from other Claude chats

Each character's own Claude can write their gear plans into one JSON file: give it `docs/gear-plan-handoff.md` and `docs/gear-plan-template.json`. When the file comes back:

```
python3 scripts/import_plan.py <file>.json     # checks it and saves data/plans/<character>.json
```

Commit and push. The plans appear as tabs next to Current gear on that character's Gear page. For Haller, plan ids `next`, `lvl34` and `lvl36` replace the planner's Next Gear, Level 34 and Level 36 tabs, and any other id adds a new tab; `"replaceAllPlans": true` in the file shows only the file's plans. Items not in the planner's catalogue are added from the file's tooltip stats.

## Trends

`trends.html` charts the key numbers from every run's `summary.json`, oldest to newest, coloured by dungeon. New runs appear on it automatically once they're in `data/runs.json`.

## Runs without all three of us

Give the run a `"chars"` list in `data/runs.json` (for example `["moray"]`) and build only those characters' data. Pickers, the compare card, Trends and the home table then skip it for the others. For a hunter run with a different healer, pass the healer as `Haller` in `VALK_PARTY` (e.g. `{"Haller":"Kitten-Foreman-Normal-US","Tank":...}`); Moray's page says "the healer", not Haller.

## Moray's Improvements

After the hunter builders, run `python3 scripts/hunter/build_moray_more.py logs/<log>.txt data/runs/<id>/moray`. It adds Multi-Shot on packs, Step back and shoot, and Skip stings on mobs about to die, each estimated from that run's own log (her ranged and melee rates, her Multi-Shot and Arcane hits), and takes the melee seconds out of the Auto Shot estimate so they aren't counted twice. Her page sorts the cards by each run's gain and marks ones under 1% of her damage as small for that run.

## Other hunter comparison

For a run with another hunter in the group, `python3 scripts/hunter/build_hunter_compare.py logs/<log>.txt data/runs/<id>/moray` writes `hunter_compare.json` (it removes it when there's no other hunter). Moray's page then shows a gold-star card, pinned first, comparing them from the same log, with gear from the armory: add the other hunter to `data/gear/others.json` (e.g. `{"ghost": "ghost-fayce"}`) and the armory job reads them.

## Party view

`python3 scripts/build_party.py logs/<log>.txt data/runs/<id>` writes `party_view.json` for a run: everyone's damage and share, party damage per second, mobs killed, enemy health, fighting time and boss times. Every Dungeons page shows it as "The party this run", and the compare card adds a line on how the party and dungeon size changed. Run it for every new run. It also splits healing by anyone other than the main healer into emergency (potions, healthstones, First Aid, Lay on Hands, other players casting heals) and built-in (Vampiric Embrace, Devouring Plague, Victory Rush, HoTs), and writes the emergency amount into the main healer's summary. A good-looking healing run with a lot of emergency healing by others is a hidden miss.

## Alts (tank pages)

Zadkiel (Haller's alt) has a Dungeons page only: `zadkiel/runs.html`. It leads with loose mobs: every mob hit on someone else is sorted by cause: area damage first (one spell from one mob landing on 2+ of the group within 1 s), then turned off Zadkiel (the mob had already attacked him, or he opened on it), then never picked up and a player started it (another player touched it first, an opening DoT included), else never picked up and the mob started it. First contact with each mob is tracked over the whole log, because an opening DoT lands before the pull's first damage. Build a run with `python3 scripts/tank/build_tank.py logs/<log>.txt data/runs/<id>/zadkiel` (adds a `zadkiel` block to that run's summary.json), then add `"zadkiel"` to the run's `chars` and `zadkiel_taken` in data/runs.json.

## Front-page splash

`data/splash.json` drives "What to go get next" on the home page: each player's biggest Next Gear upgrade, and the best place for the group (places ranked by how many players they help, then by total gain). Built by `python3 scripts/build_splash.py` after importing a plan, and by the armory job every 6 hours. Gains come from each plan's `gain_pct`; if missing, Haller's are scored with his planner's own run simulation (in a headless browser) and others are read from "About +X%" in the plan's `why`.
