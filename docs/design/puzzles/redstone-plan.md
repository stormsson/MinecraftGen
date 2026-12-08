# Redstone puzzles: plan

[↑ Puzzles](index.md)

Status: **steps 0-7 done** (in-game test, `functions()` hook, shared puzzle rule [puzzles](../../rules/puzzles.md)). All three types are built and tested in game, and post-processing places them (step 6). Play test (step 8) skipped for now. Target: Java 1.21.11, export scale 2, `interior_height` 3, Adventure mode, kids aged 10-12.

Three puzzles from the [catalog](catalog.md) and the redstone shortlist: **lights-out**, **Simon** (memory sequence) and **switchboard** (signal routing). Each one is an **alternative key source for a colored door**: the door is built as today by the [locks rule](../../rules/locks.md), but its key is not lying in a chest. It sits in a **locked chest next to the puzzle**, and the chest unlocks when the puzzle is solved.

## 1. The shared idea: puzzle = key source

```
[red door]  <---- needs ----  red key  <---- in ----  locked chest  <---- unlocked by ----  puzzle
```

- The door, the key item and the door logic do not change (`rules/locks.py`). Only *where the key comes from* changes.
- The key chest is a normal chest with a vanilla **container lock** (an item predicate, since 1.21.2): it asks for an item that does not exist, so the game says "Chest is locked". On solve: `data remove block <chest> lock`, plus sound and particles.
- The key inside is `rules.locks.key_item(ctx, color)`, so the door opens with it like any other key.
- A sign on the chest or panel says what to do ("Light all the lamps to open me").

### Adventure description

`colored_lock` gets one new optional field inside `key`:

```yaml
- id: red_door
  tool: colored_lock
  color: red
  key: {puzzle: lights_out, difficulty: 2, distance: close}
```

`puzzle`: `lights_out`, `simon`, `switchboard`. `difficulty`: 1 to 3 (default 1). Without `puzzle` the key is a plain chest, as today. `spare: true` with a puzzle is rejected (the puzzle *is* the only source).

### Markers (sidecar JSON, map cell coords)

Post-processing writes a `puzzle` marker **instead of** the `key` marker. All solution data is in the marker: the rule decides nothing (tool principle).

```json
{"kind": "puzzle", "type": "lights_out", "color": "red", "x": 12, "y": 4, "wall": "n",
 "chest": [13, 4], "params": {"start": [1,0,1, 0,0,0, 1,0,1]}}
```

| Field | Meaning |
|---|---|
| `type` | `lights_out`, `simon`, `switchboard` |
| `color` | the lock color whose key is inside the chest |
| `x`, `y`, `wall` | wall panels: the floor cell in front of the panel, and which wall (`n`, `e`, `s`, `w`). Switchboard too: its lamps are in that wall and the board runs out into the room (as built in step 5) |
| `chest` | floor cell of the locked key chest, next to the panel |
| `params` | per type, below |

### Changes outside the new rule

| Where | Change |
|---|---|
| `rules.locks.check_access` | a `puzzle` marker counts as a key of its `color` at its cell (the player must reach the puzzle). One extra line in the key list. |
| `rules/base.py` + `mcexport/datapack.py` | new optional hook `functions(ctx) -> dict[str, list[str]]`: extra functions written as `mcgen:<id>/rules/<rule>/<name>`. **Done.** Puzzles need it for `press_N`, `tick`, `solved`. Small, generic, other rules may use it later. |
| `postprocess` | place the puzzle (below), write the marker and its params from the seed. |
| `adventure.schema.json` + `description.py` | `key.puzzle`, `key.difficulty`; reject `spare` with `puzzle`. |
| dungeon map kit | nothing: the door is still drawn in its color. |

### Shared build parts (one module, `rules/puzzles.py`)

- **Key chest**: `chest[facing=..]{lock:{...impossible predicate...},Items:[key_item]}` in `model.objects`.
- **Button input**: buttons are read by **polling**, not wired. One repeating command block per puzzle, under the floor (like locks), runs `function mcgen:<id>/rules/p<N>/tick` only when a player is within 16 blocks. `tick` checks each button with `execute if block <pos> #minecraft:buttons[powered=true]` plus a per-button score for the rising edge, then calls `press_<i>`. No wiring to route, no wire to break, and it pauses when nobody is near.
- **State**: fake score holders `#<id>.p<N>.<name>` on the existing `mcgen` objective. `on_reset` resets them by name.
- **Solved**: `function .../p<N>/solved` unlocks the chest once (a `done` score stops further input), plays `ui.toast.challenge_complete`, shows a title "Solved!".
- **Reset button**: every puzzle has one, a different color, next to the panel. Puts the start state back. No soft-lock, no death.
- Buttons, signs and the chest go in `model.fixups` (placed last), like trap plates.

## 2. Lights-out (copper bulbs)

**Player:** a 3x3 grid of copper bulbs in the wall, each with a button. A press toggles that bulb and the ones above, below, left and right. Light them all.

**Build:** 9 `waxed_copper_bulb` in the wall, at feet, eye and head height (`interior_height` 3 fits exactly), 3 blocks wide: one 2-cell wall span. A stone button on each bulb. Reset button on the wall next to the grid.

**Logic:** the bulbs are the state. `press_i` toggles the bulbs in the plus pattern by command (`execute if block ..[lit=true] run setblock ..[lit=false]`, else the other way, through a temp score). `tick` checks all 9 `lit=true` → `solved`.

**Tested in game (1.21.11, step 0):** a button on a copper bulb toggles **only that bulb**, on the press, not on release. The bulb does not power its neighbors (no plus pattern, no diagonals). So: the pressed bulb toggles by itself (real redstone), and `press_i` toggles only the up/down/left/right neighbors by command. Fallback if this ever misbehaves: display blocks with no redstone behavior, all by command.

**Generation (params):** `start`: 9 values. Post-processing starts from "all lit" and presses `k` random distinct buttons: always solvable, and `k` is the minimum number of presses. Difficulty 1/2/3 = `k` 2/3/4. Reject a start that is already solved.

**Kids:** medium. A sign gives the rule: "Each button flips its lamp and its neighbors". 3x3 only.

**Space:** one wall span of 2 cells in a room, plus a free floor cell for the chest. Room at least 3x3 cells.

## 3. Simon (memory sequence)

**Player:** presses the start button. Four colored pads flash in order, with a note each. Press the pads in the same order. Classic rounds: round 1 shows 1 step, round 2 shows 2 steps... Finish the last round to win. A mistake gives a low "buzz", shows the sequence again, and the round restarts (no full restart, kind to kids).

**Build:** four pads on one wall, 2 blocks apart: `red / blue / yellow / green_concrete`, each with a button. Start button in the middle below (or a lever-looking button on a gold block). Sign: "Watch, then repeat!".

**Logic:**
- Playback is driven by `tick` with a timer score, not `schedule`: step every 15 ticks (difficulty 3: 10 ticks). A flash = `setblock` the pad to `sea_lantern` (the button stays, both are full blocks), then back to its concrete; `playsound block.note_block.harp` with a pitch per color (0.7, 0.9, 1.1, 1.3).
- During playback the pads ignore presses.
- Input: `press_i` compares `i` with step `#..pos` of the sequence (the sequence is stored as scores `#..s0`..`#..s5`, written by `on_built`). Right → next step or next round. Wrong → buzz and replay.

**Generation (params):** `sequence`: list of 0-3, from the seed. Difficulty 1/2/3 = length 3/4/5 (plus faster playback at 3). No two equal steps in a row at difficulty 1.

**Kids:** easy to medium, very readable, sound helps.

**Space:** 4 pads 2 blocks apart = 7 blocks of wall: a 4-cell wall span. Room at least 4x3 cells.

## 4. Switchboard (signal routing, real redstone)

**Player:** levers on a row of posts. Redstone dust runs on the floor from each lever through visible gates to a lamp. Find the lever settings that light the lamp. The kid can watch the dust light up and follow it.

**Logic is real redstone.** The only command is at the end: the output dust powers an **impulse command block** set in the floor under the lamp, which runs `solved`. Levers on, dust, torches, a lamp: all visible, so it teaches redstone a bit.

**Building blocks: a fixed set of templates, not free routing.**
- Each lever drives one straight **lane** of dust going north.
- A lane may pass through an **inverter** (block + redstone torch): then that lever must be OFF.
- All lanes end in a **combiner** at the back:
  - **AND** (all lanes must be on): the classic torch AND. Each lane powers a block with a torch on it, the torches feed one dust line, which powers one more block with a torch → output.
  - **OR** (difficulty 3 only): two AND groups merged on one line.
- Output line → redstone lamp + command block.

**Tested in game (1.21.11, step 0), working block lists** (relative; lanes run along x, levers face south):
- 2-input AND: stone A (0,0,0), M (1,0,0), B (2,0,0); redstone torches on top of A and B; dust on top of M; output `redstone_wall_torch[facing=south]` at (1,0,1) on M; lamp at (1,0,2); impulse command block **under** the output torch at (1,-1,1). A command block *above* the output torch makes a loop (it powers M through the dust) and burns the torch out. Truth table: only 1,1 lights the lamp and fires the block.
- 3+ inputs: input torches beyond the second do not reach the dust on M. Add a **dust bridge** one row behind: stone at (1..3,0,-1) with dust on top. Then only 1,1,1 fires.
- Inverted input: lever on stone D, `redstone_wall_torch` on the other side of D, dust from that torch into the input block. Lever OFF → input seen as on. Tested in a 3-input AND.

**Generation (params):** `formula`, e.g. `{"op": "and", "lanes": ["A", "!B", "C"]}`, or `{"op": "or", "groups": [["A", "!B"], ["C", "D"]]}`.

**As built (step 5):** the dust bridge is used for every group, and the output torch sits on the bridge stone, pointing at a lamp set in the wall. OR is several AND groups side by side, each with its own lamp. There is no command block: the puzzle controller polls the lamps. See [puzzles rule](../../rules/puzzles.md#type-switchboard).

| Difficulty | Levers | Formula | Solutions |
|---|---|---|---|
| 1 | 2 | AND of 2 lanes, 1 inverted | 1 |
| 2 | 3 | AND of 3 lanes, 1-2 inverted | 1 |
| 3 | 4 | OR of two 2-lane ANDs | 1-2 |

Checked in Python by truth table (`2^levers` cases): at least one solution, and *all off* and *all on* are not solutions (no lucky win).

**Build:** the templates are hand-made block lists (relative coords) in `rules/puzzles.py`, put together lane by lane. Dust, torches and levers go in `model.fixups` so they are placed last and nothing pulses during the build. A glass cover over the board is optional (not needed in Adventure mode).

**Footprint:** lanes 2 blocks apart. 3 lanes ≈ 7 blocks wide x 9 deep (levers, lanes, inverters, combiner, lamp): about **4x5 cells** of clear floor. 4 lanes with OR: about 5x6 cells.

**Kids:** medium to hard. Best in deeper levels. A sign: "Make the lamp light up!".

**Risk:** this is the only puzzle where redstone timing and block updates matter. Test every template in game before generating.

## 5. Placement in post-processing

Same flow as keys today, with a room filter:

1. The lock is placed as today (cut edge on the critical path).
2. Instead of a key cell, pick a **room** on the start side of the lock, not the `<` or `>` zone, not holding another puzzle, with:
   - lights-out: a straight wall span of 2 cells with a floor cell in front, plus a free floor cell next to it for the chest;
   - Simon: a straight wall span of 4 cells;
   - switchboard: a free floor rectangle of 4x5 cells (5x6 at difficulty 3) and no doors on it.
3. Prefer a dead-end room (like keys and secret rooms). No monsters and no traps in the puzzle room.
4. If no room fits, fall back to a plain key chest and add a warning.
5. `check_access` runs on the result (the puzzle counts as the key).

Max one puzzle per lock, at most 4 (one per lock color).

## 6. Steps

| # | Step | Output |
|---|---|---|
| 0 | **Done 2026-12-08.** Spike in game: copper bulb + button, container `lock` + `data remove`, button polling, AND templates (2, 3 inputs, inverted input). See section 7. | results below |
| 1 | **Done.** `functions()` rule hook + exporter support | exporter tests |
| 2 | **Done.** `rules/puzzles.py` shared parts: key chest with lock, button polling, scores, reset, solved; `check_access` change | unit tests on the command lines |
| 3 | **Done.** Lights-out build + param check (`rules/puzzle_lights_out.py`), tested in game | tests; test dungeon |
| 4 | **Done.** Simon build + param check (`rules/puzzle_simon.py`), tested in game | tests; test dungeon |
| 5 | **Done.** Switchboard templates + truth table check (`rules/puzzle_switchboard.py`), tested in game | tests; test dungeon |
| 6 | **Done.** Post-processing: `postprocess/puzzles.py`, a key source on the lock placer hook; room finder, params from the seed and difficulty, plain-key fallback. See [Puzzle keys](../../post-processing/locks.md#puzzle-keys) | tests on example maps |
| 7 | **Done.** Docs: `docs/rules/puzzles.md`, tool tables, description doc; schema `key.puzzle` / `key.difficulty` with checks (`spare` + `puzzle` rejected) | docs; description tests |
| 8 | Play test with one test dungeon holding all three, each behind its own colored door | in-game report |

Steps 3, 4 and 5 are independent once 1 and 2 are done.

## 7. Step 0 results (in game, 1.21.11)

| Test | Result |
|---|---|
| Button on copper bulb | toggles only its own bulb, on press; nothing on release; neighbors and diagonals never change |
| Container lock | `lock:{items:"minecraft:structure_void",components:{"minecraft:custom_data":{mcgen_lock:1b}}}` accepted as is; `data remove block .. lock` removes it. **Not yet checked:** the "Chest is locked" message when a player opens it (the bot cannot open containers) |
| Button polling | `execute if block <pos> #minecraft:buttons[powered=true]` accepted; true for 19 ticks per press (stone button), then false |
| Torch AND | works with the fixes in section 4: command block under the output torch, dust bridge for 3+ inputs, inverted input via lever → torch → dust |

Build notes from the test:
- A lever or button set with `setblock ..powered=true` updates only its direct neighbors, so the torch on the block behind it does not react. Real clicks work. The build always places levers OFF, so this only matters for tests and resets: a reset must re-place the input blocks too, or use `fill` over the whole board.
- Command feedback is not in the bot's chat: tests use `execute if .. run say <label>` and read the server log.

## Sources

- [ContainerLock (item predicate lock), yarn 1.21.11](https://maven.fabricmc.net/docs/yarn-1.21.11+build.3/net/minecraft/inventory/ContainerLock.html)
- [Lockable block entities (wiki template)](https://minecraft.wiki/w/Template:Nbt_inherit/Lockable/template)
