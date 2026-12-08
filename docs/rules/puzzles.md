# Rule: puzzles (tool `puzzle`)

[↑ Rules](index.md)

A puzzle is a **key source for a colored lock**. The key of the door is in a **locked chest next to the puzzle**. Solving the puzzle unlocks the chest. The door itself is the normal [locks](locks.md) door. Design and test results: [Redstone puzzles plan](../design/puzzles/redstone-plan.md).

Status: shared parts done. **No puzzle type yet** (lights-out, Simon, switchboard come next): a marker of an unknown type is skipped with a warning.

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

## Adding a type

Subclass `rules.puzzles.PuzzleType`, set `name`, and add it with `register(...)`. Methods: `check(params)`, `build(model, frame, params, place)` returning `Built(buttons, reset, data)` with model positions (or a string: why it cannot be built), and the line makers `init`, `start_state`, `press`, `tick`, `scores`, `functions`. `Frame.at(r, u, o)` gives positions on the panel: `r` blocks to the right along the wall (as the player faces it), `u` up from feet level, `o` out into the room (0 = in the wall).

## Notes

- Enable with `"rules": [..., "locks", "puzzles"]`, after `underground`.
- Needs command blocks and Adventure mode, like locks.
- Invalid markers do not stop the build: they show as export warnings.
- Tested in game (1.21.11): the lock syntax and `data remove`; button polling (a stone button reads pressed for 19 ticks); a button toggles only the copper bulb it is on. Not tested yet: the "locked" message when a player opens the chest.
