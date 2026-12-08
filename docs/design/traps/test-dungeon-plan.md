# Plan: trap test dungeon

[↑ Traps](index.md)

**Status:** historical plan, executed on 2026-12-08 (results at the end). The snowball and water stations were dropped. Goal: one small hand-written dungeon that holds one station per trap type. It proves that each trap builds and fires in Minecraft 1.21.11, through the real pipeline (map → `rules/` → datapack → `/function`).

## Scope

- In: a new rule `traps` (tool `trap`), a hand-written test map with its sidecar JSON, unit tests, a dry-run export, then (only when asked) an in-world build and a test walk.
- Out: automatic trap placement in post-processing (task 5), multi-cell traps (pit, collapsing floor, crusher), puzzles.
- No changes to `mcexport/datapack.py` or `postprocess/`. The adventure thread is editing those right now. The rule hooks and `transform` (like `locks`) are enough.

## Test map: `tests/fixtures/trap_test.txt` (+ `.json`)

Hand-written, not generated, so it does not depend on post-processing. Start room, then one straight 1-cell corridor (walls on both sides). Each trap sits in its own station, `..^..`, and a door `+` closes each station, so water and mobs stay inside. Sketch, 9 stations:

```
#####
#...###########################################################
#.<.+..^..+..^..+..^..+..^..+..^..+..^..+..^..+..^..+..^..+.>.#
#...###########################################################
#####
```

Sidecar markers, in cell coordinates and in the shape used by the [tool catalog](../../post-processing/tools.md):

| # | `type` | Params | What should happen | Kid |
|---|---|---|---|---|
| 1 | `dart_plate` | `ammo: wind_charge` | knockback, no damage | 3 |
| 2 | `dart_plate` | `ammo: snowball` | small knockback | 3 |
| 3 | `dart_plate` | `ammo: arrow` | damage (checks the "hard" variant) | 2 |
| 4 | `tripwire` | `ammo: snowball` | string fires dispensers on both walls | 3 |
| 5 | `water` | none | water appears and pushes back; the next step removes it | 3 |
| 6 | `potion` | `effect: slowness` | splash potion, slowness for a few seconds | 3 |
| 7 | `checkpoint` | `target: [x, y]` (the cell after the previous door) | teleport back and title "Try again!" | 3 |
| 8 | `sculk` | `effect: darkness` | walking triggers it, sneaking does not | 3 |
| 9 | `powder_snow` | none | player sinks and slows; must climb out | 3 |

A `^` with no marker gets the default `dart_plate` with `snowball`.

## Build at scale 2

The current config has no `scale`, so the default 2 applies: each cell is 2×2 blocks, walls are 2 blocks thick, and the corridor is 2 blocks wide. Every trap must cover the whole 2×2 cell, or the player walks around it. The rule maps a cell to its block area the same way `locks` does (`region()`).

Per station, for a corridor running east-west (walls to the north and south), with floor at `y0` and feet at `y0+1`:

| Type | Blocks |
|---|---|
| `dart_plate` | stone pressure plate on all 4 floor blocks. 4 dispensers in the inner wall layer at feet level, one next to each plate, facing it. Each plate touches exactly one dispenser, so no wiring is needed. Every dispenser holds 64 rounds (`Items` NBT). |
| `tripwire` | tripwire hooks in the inner wall layer, facing each other, with 2 strings between them. A dispenser next to each hook in the same wall layer, facing across. |
| `water` | plates as above, 1 dispenser per side holding a `water_bucket`. |
| `potion` | plates as above, dispensers holding `splash_potion` with `potion_contents {potion:"minecraft:slowness"}`. |
| `checkpoint` | plates on all 4 blocks. An impulse command block under each plate runs `tp @p[distance=..2] <target>`, and a chain block shows the title. |
| `sculk` | sculk sensor on 1 floor block. A command block under it runs `effect give @a[distance=..6] darkness 6`. Deterministic, and no Warden. |
| `powder_snow` | the 4 floor blocks become powder snow, 1 block deep. |

All blocks go into the model in `transform`, like `locks`. The normal build places them, and reset clears them. Build order follows the exporter phases: shell first, then objects. Triggers (plates, strings) must be placed after mechanisms. If the model has no later phase for them, use `on_built` for the trigger lines.

The rule handles corridors running north-south too: it reads the wall sides from `model.roles`. For the test map, east-west is enough.

## Steps (when told to execute)

### A. Offline (no world)

1. **`rules/traps.py`**: rule `traps` with `TOOL` (types, params, limits) and `check_traps(rows, markers)`. The check confirms the cell is `^`, has the walls its type needs, is at least 3 cells from `<`, and leaves `>` reachable. Then `transform` builds each type. Register it in `rules/__init__.py`.
2. **`tests/fixtures/trap_test.txt` + `trap_test.json`**: the map above, with 9 `trap` markers.
3. **`tests/test_traps.py`**:
   - the expected blocks and states appear at scale 1 and 2;
   - the check rejects a trap without walls and a trap next to `<`;
   - an unknown type gives a warning, not a crash.
4. **Config**: add `"traps"` to `export.rules` in `config.json` and `config.example.json`.
5. **Dry run**: `python -m mcexport tests/fixtures/trap_test.txt --dry-run`, then read the trap lines in the written `.mcfunction`.
6. **Docs**: `docs/rules/traps.md`, rows in `docs/rules/index.md`, `docs/rules/tools.md` and `docs/post-processing/tools.md` (status "rule done"), and the `^` note in `docs/architecture/exporter.md`.

### B. In world (only after your go)

1. `python -m mcexport tests/fixtures/trap_test.txt`, `/reload`, then `/function mcgen:trap_test` at the fixed build spot.
2. The MCP bot walks the stations one by one with `move-to-position`. It is op, so it reads state through chat commands (`/data get entity <bot> Health`, `active_effects`, `Pos`) and `read-chat`.

| Station | Pass if |
|---|---|
| 1, 2 | bot position moves back after the step, health unchanged |
| 3 | health goes down |
| 4 | dispensers fire when the string is crossed (projectiles or position change) |
| 5 | `get-block-info` shows water after the step, and no water after the next step |
| 6 | `active_effects` contains slowness |
| 7 | bot position = the target cell |
| 8 | `active_effects` contains darkness |
| 9 | `get-block-info` = powder snow, bot Y goes down |

3. You walk it once yourself in Adventure mode, to judge the fun and kid safety (the bot cannot sneak, so station 8 sneaking is a manual check).
4. `/function mcgen:trap_test/reset`.

## Risks to verify (first in step B)

| Risk | Fallback |
|---|---|
| A tripwire hook in a niche in a 2-thick wall does not power the dispenser next to it | hook attached to the dispenser itself, or a command block trigger |
| Water from the dispenser washes away the strings or plates of the same station | a 1-block step at the station ends, or drop the water station |
| Powder snow 1 block deep traps the player | the floor around it 1 block lower, or a ladder |
| Dispensers run out after 64 shots | ammo is refilled on reset; fine for testing |
| Trap blocks are placed in the same phase as the floor, so a plate pops off | move the plate lines to `on_built` |

## Effort

About half a day for A and under an hour for B, plus fixes from the risk list.

## Results (2026-12-08, Minecraft 1.21.11, scale 2)

Map: [tests/fixtures/trap_test.txt](../../../tests/fixtures/trap_test.txt). Rule: [traps](../../rules/traps.md). The bot walked every station, and the state was read with `tellraw` (Health, `active_effects`, dispenser `Items`, a `damage_taken` score).

| # | Trap | Result |
|---|---|---|
| 1 | dart_plate, wind charge | pass: fires, pushes about 1.7 blocks, no damage |
| 2 | dart_plate, snowball | pass |
| 3 | dart_plate, arrow | pass after the fix: 3 HP damage |
| 4 | tripwire, snowball | pass: both dispensers fire (a hook powers the dispenser next to it) |
| 5 | potion, slowness | pass |
| 6 | checkpoint | pass: teleported to the exact centre of the target cell |
| 7 | sculk, darkness | pass: walking past gives darkness (sneaking not tested: the bot cannot sneak) |
| 8 | powder_snow | pass: sinks 1 block, freezes, can walk out |

Changes from the plan:

- **No water station.** A dispenser cannot place water on a block that holds a pressure plate.
- **Checkpoint in a 3-wide room.** On a 1-cell corridor it would send the player back forever, so the player must be able to walk around it.
- **Dart plates fire across the cell.** In the first build, the dispenser next to the plate fired, but a projectile that starts inside the player's block misses. Now a command block under each plate pulses a redstone block behind the dispenser at head height in the opposite wall (2 blocks away), and a chain block puts the wall back in the same tick. The dispenser still fires. So `dart_plate` and `potion` need scale 2 or more.
