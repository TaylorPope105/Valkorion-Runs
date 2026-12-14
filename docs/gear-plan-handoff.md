# Gear plan hand-off for the Valkorion site

Give this file to the Claude that plans a character's gear (Haller's, Aeneran's or Moray's). It asks that Claude to write the character's **gear plans** in one JSON file. The player brings the file back to the Claude that runs the site (https://taylorpope105.github.io/Valkorion-Runs/), which drops it in and the plans show up on the character's Gear page as extra tabs next to Current gear.

## What to send back

One JSON file named `<character>-gear-plan.json` (for example `aeneran-gear-plan.json`), following `gear-plan-template.json` exactly. Send the file itself, or paste the JSON in a code block.

## Rules

- **`schema`** must be `"valkorion-gear-plan/1"`. **`character`** is `Haller`, `Aeneran` or `Moray`. **`updated`** is today's date (YYYY-MM-DD). **`author`** says who wrote it.
- **`plans`** is a list, in the order the tabs should appear. Use as many or as few plans as fit how you plan this character: one "Next Gear", or a plan per level band, or plans split by dungeon. There's no fixed set. Each plan has:
  - **`id`**: short, lowercase, no spaces (`next`, `lvl34`, `lvl36`). For Haller, use `next`, `lvl34` and `lvl36` to replace the planner's Next Gear, Level 34 and Level 36 tabs.
  - **`label`**: the tab's name ("Next Gear", "Level 34").
  - **`level`**: the level range it's for, as text.
  - **`summary`**: one or two plain sentences.
  - **`route`**: where to go, one line per dungeon/quest hub/AH, in the order to do them.
  - **`slots`**: an object keyed by these slot names only:
    `head neck shoulder back chest shirt tabard wrist hands waist legs feet f1 f2 t1 t2 main off ranged`
    (`f1`/`f2` are the rings, `t1`/`t2` the trinkets, `main`/`off`/`ranged` the weapons). Leave out slots the plan doesn't change: they carry over from the plan before it in the list, and the first plan starts from the character's current gear (read from the armory).
- Each slot has:
  - **`item`**: exact in-game name. Use `""` for "leave empty" and say why in `why`.
  - **`quality`**: `poor`, `com`, `unc`, `rare` or `epic`.
  - **`stats`**: the tooltip lines, comma-separated, exactly like the game writes them: `+9 Intellect`, `+7 Spell Power`, `+14 Shadow Damage`, `+12 Agility`, `+3 Mana Regeneration per 5 sec`, `Equip: ...`. The site adds up every `+N Something` line, so keep that format.
  - **`source`**: boss and dungeon, quest and zone, "Crafted (Tailoring)", or "Auction house".
  - **`drop`** (optional): drop chance or price as text.
  - **`req`** (optional): required level, a number.
  - **`owned`** (optional): `true` if the player already has it.
  - **`gain_pct`** (asked for on every upgrade): how much better this one item makes the character than what they wear now in that slot, as a number of percent, e.g. `3.5` for about +3.5%. Score it on a full dungeon run with the rest of their current gear unchanged: damage per second for damage dealers, sustainable healing per second over a run for healers. Use `0` for slots that don't change, and leave it out for empty slots. The site's front page uses it to show each player's biggest upgrade and the best place for the whole group to go.
  - **`why`**: one short reason for the pick.
  - **`alternatives`** (optional): backups, each with `item`, `stats`, `source`, `why`.
- **Use the player's in-game tooltips over websites** when they differ, and say in `why` when a number is a guess.
- Plain JSON only: double quotes, no comments, no trailing commas.

## Checking it

Before sending, check the JSON parses (any JSON validator) and every slot key is from the list above.
