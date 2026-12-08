# Rule: traps (tool `trap`)

[↑ Rules](index.md)

One-cell traps on `^` cells. The rule builds what the markers say and decides nothing. Design and research: [Traps](../design/traps/index.md).

## Markers (sidecar JSON, map cell coords)

```json
{"kind": "trap", "x": 7, "y": 2, "type": "dart_plate", "ammo": "wind_charge"}
```

| `type` | Params | Built as (per block of the cell, so a 2×2 cell at scale 2 is fully covered) |
|---|---|---|
| `dart_plate` | `ammo`: `wind_charge` (default), `arrow` | stone pressure plates; under each, a command block pulses a redstone block behind a dispenser at head height in the wall **across** the cell (2+ blocks away), then a chain block puts the wall back |
| `potion` | `effect` (default `slowness`) | same as `dart_plate`, dispensers hold splash potions |
| `tripwire` | `ammo` | hooks set in the two opposite walls, string across, a dispenser next to each hook |
| `checkpoint` | `target`: cell `[x, y]` | plates; under each, a command block (title "Try again!") and a chain block that teleports to `target` |
| `sculk` | `effect` (default `darkness`) | sculk sensor set in a wall, a command block behind it gives the effect within 4 blocks. Sneaking does not trigger it. |
| `powder_snow` | none | the floor of the cell becomes powder snow |

A marker without `type` is a `dart_plate` with wind charges. Snowballs were dropped: too weak to matter. Check a map with `rules.traps.check_traps(rows, markers)`: `^` cell, at least 3 cells from `<`, walls the type needs, valid params, exit reachable.

## Notes

- **Tested in game (1.21.11):** a projectile that starts inside the player's block misses. So a plate never fires the dispenser next to it, and `dart_plate` and `potion` need export scale 2 or more (a warning at scale 1). A tripwire hook powers the dispenser next to it.

- Mechanisms go in `model.objects`. Plates and strings go in `model.fixups`, which are placed last, so nothing fires during the build and hooks see their string.
- Put `traps` after `underground` in `export.rules`, because underground moves the model.
- A checkpoint covers the whole cell: put it where the player can walk around it, or the player loops.
- No `water` trap: a dispenser cannot place water on a cell that holds a pressure plate. See the [test dungeon plan](../design/traps/test-dungeon-plan.md).
- Needs command blocks (checkpoint, sculk), like `start_teleport`.
