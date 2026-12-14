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

## Adding a run (by hand, until it's automated)

1. Put the log in `logs/`.
2. In `scripts/build_run_data.py` (and `scripts/hunter/build_run_data.py`), check `NAMES` matches the group.
3. Run each builder into a new folder `data/runs/<yyyy-mm-dd-dungeon>/<name>/`:
   ```
   python3 scripts/build_haller.py logs/<log>.txt data/runs/<id>/haller
   python3 scripts/build_examples.py logs/<log>.txt data/runs/<id>/aeneran
   python3 scripts/build_aggro.py    logs/<log>.txt data/runs/<id>/aeneran
   python3 scripts/hunter/build_hunter_examples.py logs/<log>.txt data/runs/<id>/moray
   python3 scripts/hunter/build_aggro.py           logs/<log>.txt data/runs/<id>/moray
   ```
   For Moray, rename the `who` value `Aeneran` → `Moray` in `details.json` and the `aeneran` column → `moray` in `mana.json` (the hunter scripts reuse the shadow priest's field names).
4. Add the run to the top of `data/runs.json`.

Notes:
- Max-mana axes are hard-coded (Haller 2719, Aeneran 2419, Moray 1245); update them as characters level.
- Moray's "Bring Crouton" improvement card is known to be wrong: he has Lone Wolf (+20% damage without a pet).
- Everything here is public, logs included.
