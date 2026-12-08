# Rule: puzzles (tool `puzzle`)

[↑ Rules](index.md)

A puzzle is a **key source for a colored lock**. The key of the door is in a **locked chest next to the puzzle**. Solving the puzzle unlocks the chest. The door itself is the normal [locks](locks.md) door. Design and test results: [Redstone puzzles plan](../design/puzzles/redstone-plan.md).

Status: shared parts and **lights-out** done. Simon and switchboard come next. A marker of an unknown type is skipped with a warning.

## Markers (sidecar JSON, map cell coords)

```json
{"kind": "puzzle", "type": "lights_out", "color": "red", "x": 12, "y": 4, "wall": "n",
 "chest": [13, 4], "params": {}}
```

| Field | Meaning |
|---|---|
| `type` | a key of `rules.puzzles.TYPES` |
| `color` | lock color (red, blue, yellow, green): the chest holds that key |
| `x`, `y`, `wall` | floor cell in front of the panel; the panel is in the wall on side `wall` (`n`, `e`, `s`, `w`) of that cell |
| `chest` | floor cell `[x, y]` of the locked chest, not the puzzle cell |
| `params` | per type: the solution data, chosen by post-processing |

The puzzle replaces the `key` marker of its color. `rules.locks.check_access` counts a puzzle marker as a key at its cell.

## What it builds (every type)

- **Locked chest** with the key (`rules.locks.key_item`) and a vanilla container lock: `lock:{items:"minecraft:structure_void",components:{"minecraft:custom_data":{mcgen_lock:"<dungeon>:p<N>"}}}`. No item matches it, so the game says the chest is locked.
- **Controller**: a repeating command block 2 blocks under the floor in front of the panel, running `function mcgen:<dungeon>/rules/puzzles/p<N>/tick` while a player is within 16 blocks. Every position in the puzzle functions is relative (`~`) to it, so they stay right when the exporter moves the model.
- Functions under `rules/puzzles/p<N>/`:

| Function | Does |
|---|---|
| `tick` | stop if solved; `init` once; for each button, `press_<i>` on the rising edge (`#minecraft:buttons[powered=true]` + score `b<i>`); reset button → `reset`; then the type's own tick lines |
| `init` | first tick a player is near: type setup (sequences, timers) |
| `press_<i>` | the type's reaction to button `i` |
| `reset` | the type's start state |
| `solved` | score `done` = 1, `data remove block <chest> lock`, challenge sound, title "Solved!", particles |

- Scores: fake holders `#<dungeon>.p<N>.<name>` on the `mcgen` objective. `on_reset` resets them all by name.
- Buttons, levers and dust go in `model.fixups` (placed last), blocks in `model.objects`.

## Type `lights_out`

A 3x3 grid of `waxed_copper_bulb` in the wall, at feet, eye and head height (needs `interior_height` 3), 3 blocks wide from the left block column of the marker cell. A stone button on each bulb. A press toggles that bulb and its up/down/left/right neighbors; all 9 lit solves it. Code: `rules/puzzle_lights_out.py`.

```json
"params": {"start": [1,0,1, 0,0,0, 1,0,1]}
```

- `start`: 9 values, row by row from the top left as the player faces the wall, 1 = lit, not all 1. Make it with `start_from_presses(presses)` or `random_start(rng, k)`: k distinct presses from all lit, so the same k presses solve it.
- Space: wall blocks for the whole 3x3 panel and free blocks in front of it, plus a wall block with free space in front at eye height just right of the panel (else just left) for the reset button. If both sides are free, the other one gets a sign: "Each button flips its lamp and the lamps next to it".
- Logic: the button on a bulb toggles that bulb by itself (real redstone). `press_<i>` toggles only the neighbors with `setblock`, keeping each bulb's `powered` state, so a bulb whose own button is still down does not toggle again. `tick` calls `solved` when all 9 are lit. `reset` and `init` set the start pattern. Extra score: `tmp`.
- Tested in game (1.21.11) with `tests/fixtures/puzzle_lights_out.txt`: start pattern, a wrong press (plus pattern), the reset button, the solving press (chest lock removed), the sign text.

## Adding a type

Subclass `rules.puzzles.PuzzleType`, set `name`, and add it with `register(...)`. Methods: `check(params)`, `build(model, frame, params, place)` returning `Built(buttons, reset, data)` with model positions (or a string: why it cannot be built), and the line makers `init`, `start_state`, `press`, `tick`, `scores`, `functions`. `Frame.at(r, u, o)` gives positions on the panel: `r` blocks to the right along the wall (as the player faces it), `u` up from feet level, `o` out into the room (0 = in the wall).

## Notes

- Enable with `"rules": [..., "locks", "puzzles"]`, after `underground`.
- Needs command blocks and Adventure mode, like locks.
- Invalid markers do not stop the build: they show as export warnings.
- Tested in game (1.21.11): the lock syntax and `data remove`; button polling (a stone button reads pressed for 19 ticks); a button toggles only the copper bulb it is on. Not tested yet: the "locked" message when a player opens the chest.
