# Rule: puzzles (tool `puzzle`)

[↑ Rules](index.md)

A puzzle is a **key source for a colored lock**. The key of the door is in a **locked chest next to the puzzle**. Solving the puzzle unlocks the chest. The door itself is the normal [locks](locks.md) door. Design and test results: [Redstone puzzles plan](../design/puzzles/redstone-plan.md).

Status: shared parts and all three types done and tested in game: **lights_out**, **simon**, **switchboard**. Post-processing places them from `key: {puzzle, difficulty}` in the adventure description ([Puzzle keys](../post-processing/locks.md#puzzle-keys)). A marker of an unknown type is skipped with a warning. Test maps: `tests/fixtures/puzzle_lights_out.txt` and `tests/fixtures/puzzle_rooms.txt` (Simon, 3-input AND switchboard, OR switchboard).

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

## Type `simon`

Four pads in the wall flash a sequence with a note each; the player repeats it. Round 1 shows the first step, round 2 the first two, and so on. Finishing the last round solves it. A wrong press buzzes and shows the same round again. Code: `rules/puzzle_simon.py`.

```json
"params": {"sequence": [0, 2, 1, 3], "step": 15}
```

- `sequence`: 1 to 8 pad indexes 0-3 (red, blue, yellow, green, left to right). `random_sequence(rng, length, no_repeat)` makes one. `step`: ticks per shown step, 6 to 40, default 15.
- Build: concrete pads at right 0, 2, 4, 6, eye height, a stone button on each. The gold start button (a polished blackstone button on a gold block) is at right 3, feet height, and works as the reset: it starts again at round 1. A sign "Press the gold button, watch, then repeat!" goes above it if there is room. Needs 7 blocks of wall: a 4-cell span at scale 2.
- Logic: driven by the controller tick with a timer score, no `schedule`. A flash swaps the pad to a sea lantern (the button stays on it). Presses only count while it is the player's turn. Scores: `state` (0 idle, 1 showing, 2 input), `round`, `pos`, `timer`, `cur`, `flash`, `len`, `step`, `on`, `s0`..`s7`. Extra functions: `off`, `show`, `next`, `your_turn`, `good`, `bad`, `light_<i>`.
- Buttons are read in index order. Two pads pressed in the same game tick count in that order, not in the order they were pressed. A person cannot really press that fast.

## Type `switchboard`

Levers drive lanes of redstone dust into torch AND gates. Light a lamp to solve it. Real redstone, all visible. Only the win check is a command: the controller polls the lamps. Code: `rules/puzzle_switchboard.py`.

```json
"params": {"formula": {"op": "and", "lanes": ["A", "!B", "C"]}}
"params": {"formula": {"op": "or", "groups": [["A", "!B"], ["!C", "D"]]}}
```

- One lane per lever letter (A-D), up to 4 lanes, at least 2 lanes per AND group. `!` marks an inverted lane: that lever must be OFF. `or`: one AND group per lamp, and any lit lamp solves it. Checked by truth table: at least one solution, and neither all OFF nor all ON solves it.
- Build, on the floor in front of the wall, lanes 2 blocks apart, for each group:

| Out from the wall | Blocks |
|---|---|
| 0 | redstone lamp (in the wall) |
| 1 | output wall torch on the bridge stone, pointing at the lamp |
| 2 | dust bridge: stones under dust, across the group |
| 3 | per lane an input stone with a torch on top; between lanes a stone with dust on top |
| 4, 5 | lane: dust, dust (normal) or dust, wall torch on D (inverted) |
| 6 | block D |
| 7 | lever on D, facing the player |

  A lane at 2k blocks to the right. Needs a clear floor of (2 x lanes - 1) x 7 blocks plus room to stand in front of the levers: 4x4 cells at scale 2 for 4 lanes, plus one row to stand in. A sign goes on the wall next to the board if there is room.
- Every block is placed in its settled state for all levers OFF (torch `lit`, dust connections and power), so nothing flickers when the build ends. The lamps are checked only 2 s (40 ticks) after `init`. Extra score: `wait`. There is no reset button: the levers flip back by hand.
- This is the tested torch AND with the dust bridge from step 0 (section 4 of the plan). Here the output torch sits on the bridge stone instead of the middle input block. The command block under the output torch is replaced by the controller polling the lamp.

## Adding a type

Subclass `rules.puzzles.PuzzleType`, set `name`, and add it with `register(...)`. Methods: `check(params)`, `build(model, frame, params, place)` returning `Built(buttons, reset, data, points)` with model positions (`points`: named lists of positions, like the bulbs or lamps, made controller-relative with the buttons) (or a string: why it cannot be built), and the line makers `init`, `start_state`, `press`, `tick`, `scores`, `functions`. `Frame.at(r, u, o)` gives positions on the panel: `r` blocks to the right along the wall (as the player faces it), `u` up from feet level, `o` out into the room (0 = in the wall).

## Notes

- Enable with `"rules": [..., "locks", "puzzles"]`, after `underground`.
- Needs command blocks and Adventure mode, like locks.
- Invalid markers do not stop the build: they show as export warnings. So does a puzzle whose chest or controller would land on a block of its own panel.
- Tested in game (1.21.11): the lock syntax and `data remove`; button polling (a stone button reads pressed for 19 ticks); a button toggles only the copper bulb it is on. Not tested yet: the "locked" message when a player opens the chest.
