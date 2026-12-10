# Locks and keys placement

[↑ Post-processing](index.md)

Code: `postprocess/locks.py` (`place_locks`, `gates`). Registered as the `locks` placer in `postprocess/registry.py`, right after the [first room](start-room.md) and before the [monsters](monsters.md). Random stream: `"<seed>:colored_lock"`. The rule that builds the doors and keys is [locks](../rules/locks.md).

Every `colored_lock` entry of the [description](adventure-description.md) becomes `lock` markers (on doors) and a `key` marker. The result always passes the [checks](checks.md): every key is reachable with the keys found before it, and `>` is reachable.

## How it works ("mission graph")

1. **Gates.** A gate is a set of at most 3 cells (`MAX_GATE_DOORS`) that together cut `<` from `>`. Candidate cells are doors `+` and **passage cells**: floor in a 1-wide corridor, walls `#` on two opposite sides. Runs of adjacent candidate cells (a corridor) count as one edge of the area graph; one cell of the run closes it (an existing door if the run has one, else its middle cell). The search grows a region from the exit's area, one neighbouring area at a time (farthest from `<` first), and records each border of at most 3 corridors. The regions are nested, so gates come from the exit backward. A lock closes every cell of its gate, all of its color: DCSS layouts have loops, so a lock often closes two or three doors.
2. **Passage cells become doors.** A gate cell that is not `+` is turned into a door in the output map (`postprocess` writes the edited `.txt`; the sidecar lists them in `postprocess.doors_added`). The input map is not changed.
3. **Order.** `behind: X` puts the entry's gate deeper than X's, `before: X` less deep. A depth-first search with the tool's random stream finds one gate per entry, each deeper than the one before and sharing no cell with it. `distance: close | far` prefers the shallowest or deepest gates, `near: <lock id>` gates close to that lock. A gate must leave at least 12 room-floor cells on its start side (`MIN_SIDE`), so a key fits there, and something behind it.
4. **Keys**, nearest lock first, on the **start side**: the cells the simulated player reaches with the keys placed so far (`postprocess.checks.walk`), its own gate and every deeper gate still locked. Only room cells (not corridors: a key chest would block them), not next to a door, not on the staircase line of the [first room](start-room.md). The key's own words:
   - `behind: <lock>`, `before: <lock>`: hard (story order);
   - `near`, `in_room`, `path`, `distance`: wishes; when one leaves no cell it is dropped with a warning (a map without a `treasure` room still gets its key);
   - none: cells off the critical path and far from the door first (more exploring).
5. **Spare key** (`key.spare: true`): a second key of the color, on the start side, nearest to `<`.
6. **Texts**: every key and puzzle marker gets `name` and `lore`: the key's own `name` / `lore`, else the default of the description `language` (`key_texts`: "Red key" / "Opens the red door", "Chiave rossa" / "Apre la porta rossa").

**Locks are optional.** A map does not need any, and the sample adventures leave `required` off their locks. An entry that is not required and finds no gate or no key cell is skipped with a warning (lock and key); entries `behind` it are placed as if it were not there. A `required: true` entry in the same case makes the placement retry with a derived seed; after the last attempt `python -m postprocess` fails and names the entry: `required` on a lock means "no adventure without this door".

## Exit-room fallback

Open caves and maps with no chokepoint (most cave, forest, swamp and city generators) have no gate. When no chain of gates fits and the **last entry in story order is required**, that entry locks the **exit room** instead (`exit_room`), with a warning (`<id>: no chokepoint between '<' and '>', the red lock closes the exit room instead (N door cells)`):

- Door cells may be any cell of an **opening**: a straight run of 1 to 3 floor cells with a wall, tree or lava at both ends, crossed by the passage (`openings`). Doors and 1-wide passages are openings too.
- The cut is a minimum vertex cut between `>` and a ball around `<` that shrinks step by step; the first cut of at most 9 cells (`EXIT_ROOM_DOORS`) that leaves 12 room-floor cells on the start side wins. It closes the smallest enclosure around `>`; in a corner that can be the cells right next to the staircase.
- Every cut cell becomes a door, of the entry's color (`postprocess.doors_added`, as for passage cells). A row of door cells faces along the passage when exported (`mcexport.voxels._door_facing`).
- The key goes on the start side as usual.

Only **one** entry per map can take it. The entries before it still need real gates, shallower than the exit room; when they have none the placement fails with "the exit room can be locked for one lock only, and the locks before it have no chokepoint shallower than the exit room". So on a cave map an adventure with two required locks fails; with one required lock (the others optional) it builds. When `>` stands in an open area with no small cut around it, the message says "the exit has no closable enclosure either".

`golden_carrot` with both locks set to required (red, blue behind it), 10 runs per generator (5 map seeds x 2 postprocess seeds; `basic_1` and `basic_river_10`: the example map, 10 postprocess seeds), and the same with blue optional (the sample itself now has both optional, see below):

| generator | both locks required: pass | fallback used | blue optional: pass | fallback used |
|---|---|---|---|---|
| spotty | 4/10 | 4 | 6/10 | 2 |
| cellular | 0/10 | 0 | 8/10 | 8 |
| forest | 0/10 | 0 | 10/10 | 10 |
| swamp | 0/10 | 0 | 6/10 | 6 |
| chaotic_city | 2/10 | 0 | 8/10 | 6 |
| basic_1 | 0/10 | 0 | 10/10 | 0 |
| basic_river_10 | 0/10 | 0 | 10/10 | 10 |

## Markers

```json
{"kind": "lock", "id": "red_door", "source": "red_door", "x": 10, "y": 3, "color": "red"}
{"kind": "lock", "id": "red_door_2", "source": "red_door", "x": 20, "y": 9, "color": "red"}
{"kind": "key", "id": "red_door_key", "source": "red_door", "x": 4, "y": 1, "color": "red"}
```

All markers of an entry carry `source: <entry id>`; `required` entries are found by it in the [checks](checks.md).

## Hand-placed markers win

A color that already has a `lock` marker in the input sidecar is left alone, with a warning: its locks and keys stay as placed. Hand-placed locks also count as walls for the gate search and stay closed in the walk until their key is reached. The test fixture `tests/fixtures/basic_124_guerriero.json` works this way.

## Key sources: the puzzle extension point

`key: {puzzle: ...}` entries (added by the puzzle work) get their key from a puzzle instead of a chest. This module only offers the hook; the puzzle placement registers itself:

```python
from postprocess.locks import KeyRequest, register_key_source

def place_puzzle(req: KeyRequest) -> dict | None:
    # req.cells: free floor cells on the start side, best first; req.source: the entry's key dict
    x, y = req.cells[0]
    return {"kind": "puzzle", "type": req.source["puzzle"], "color": req.color, "x": x, "y": y,
            "wall": "n", "chest": [x + 1, y], "params": {}}

register_key_source("puzzle", place_puzzle)
```

The function is called in place of the plain key with a `KeyRequest` (`info`, `entry`, `color`, `source`, `cells`, `markers`, `rng`: the `colored_lock` stream). It returns the marker to add, `{kind: "puzzle", type, color, x, y, wall, chest: [x, y], params}`, which counts as a key of its color in the walk and in `rules.locks.check_access`; or `None` for a plain key, with a warning. Without a registered function, a `puzzle` key falls back to a plain key with a warning. A marker's `cells` (its footprint) are taken: no later key goes there.

## Puzzle keys

`postprocess/puzzles.py` is the registered source (imported by `postprocess.registry`). For `key: {puzzle: lights_out | simon | switchboard, difficulty: 1-3}`:

1. **Params** from the `colored_lock` stream and the difficulty (`params_for`):

| Type | Difficulty 1 | 2 | 3 |
|---|---|---|---|
| `lights_out` | 2 random presses from solved | 3 | 4 |
| `simon` | 3 steps, no pad twice in a row, 15 ticks a step | 4 steps | 5 steps, 10 ticks a step |
| `switchboard` | AND of 2 lanes, 1 inverted | AND of 3 lanes, 1-2 inverted | OR of two 2-lane ANDs, 1 inverted in each |

2. **Room**, from `req.cells` (free room cells on the start side of the lock, best first: the first fitting cell wins). In map cells, for export scale 2 and `interior_height` 3:
   - lights-out: 2 floor cells along a straight wall (`#` behind each), the chest cell one cell out in front;
   - Simon: 4 cells along a straight wall, chest in front;
   - switchboard with n lanes: n cells along a wall and 4 rows out from it (board plus the row in front of the levers), chest beside the lever row; the board must not cut any cell off from `<`.
   Every cell is in one zone. Kept away from `<` and `>` (their whole zone when it has at most 200 cells, else 6 and 4 cells around them), 3 cells from the entrance staircase, and 8 cells from another puzzle. When the start room is the only area before the door (the first lock shuts it), the puzzle may go there, 3 cells from `<`: on `roguey_1` with `puzzle_test.yaml` this took the fit rate over seeds 1-20 from 42 to 59 of 60 puzzles.
3. The marker gets `id` `<lock id>_puzzle`, `source`, `difficulty`, and `cells`: the panel row, board and chest. Monster placement keeps 5 cells away from those cells, and decoration leaves them free.
4. No room fits: `None`, so a plain key and the warning `no room fits a '<type>' puzzle here`.

On the example maps (3 puzzle locks each, 2 seeds), 34 of the 44 keys became puzzles, and the rule built every one of them without a warning. Maps with doorless caves and short gates fall back to plain keys more often.

## Not done

- `in_room` and `path` on the lock entry itself (a gate is on the critical path by definition).
- `door_sign` (needs the `sign` tool).
- Closing loops by walling a door, for maps with no gate.
- A second fallback lock on maps with no chokepoint (nested enclosures around `>`): today only one entry per map can use the exit room.
