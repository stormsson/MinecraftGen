# Decoration

[↑ Post-processing](../index.md)

Status: **done**. Code: `postprocess/decoration.py` (placement), `rules/decor.py` (blocks), data in `postprocess/decor/`, tests in `tests/test_decoration.py`. Enable the rule with `"rules": [..., "decor"]` in `config.json` (after `underground` and `materials`).

Decoration adds items that make the dungeon look alive: torches, banners, cobwebs, barrels, bones, bookshelves. They have no game logic. They never block a path, never hurt the player and never hide gameplay blocks.

Like every other content, decoration follows the [tool contract](../../rules/tools.md): post-processing writes `decor` markers in the sidecar JSON, the [decor rule](../../rules/decor.md) turns them into blocks. The grid is not changed.

**What to place in a room is data, not code.** Each room type is a [ruleset](rulesets.md) file: how to recognise the room and which items it gets. Adding or changing a room type means adding or editing one YAML file. The code keeps only what must never change: seeding and the [safety rules](#safety-rules-fixed-in-code).

**Audience:** players aged 10-12. A spooky look is fine (skulls, bones, cobwebs, dim corners, soul fire light). Decoration never damages, poisons or traps the player: danger is the job of monsters and traps.

## Documents

- [Rulesets](rulesets.md): the file format of a room type (match, pick, items)
- [Room types](room-types.md): the default rulesets shipped with the project
- [Items](items.md): the item catalog (Minecraft blocks, slot, blocks movement or not)

## Pipeline

1. Runs **last** in post-processing, after the first room, monsters and every other tool, so it can avoid their cells.
2. Load the item catalog and every ruleset (files sorted by name). Validate them against the schema; any error stops the run with the file name.
3. For each room (zone of `MapInfo`, by zone id): pick its ruleset ([how](rulesets.md#how-a-room-gets-its-ruleset)), then place its items.
4. Apply the `corridor` and `water` rulesets to the corridor and water cells of every zone.
5. Check reachability ([P4](#safety-rules-fixed-in-code)), write the markers.

## Seed: same seed, same dungeon

### How seeds work today

| Seed | Set by | Stored in | Used for |
|---|---|---|---|
| map seed | `python -m mcgen --seed N` | sidecar `seed` (else the file name `<generator>_<seed>`) | the map grid; block mix of the [materials](../../rules/materials.md) rule: `crc32("{seed}:{role}:{x}:{y}:{z}")` |
| post-processing seed | `python -m postprocess ... --seed N` (default 1) | sidecar `postprocess.seed` | one `random.Random(seed)`, shared in order: [first room](../start-room.md), then [monsters](../monsters.md) |

The shared generator is order sensitive: a tool that draws one more number changes every tool after it.

### Rules for decoration

| # | Rule |
|---|---|
| S1 | Decoration uses the **post-processing seed**. No new CLI option. |
| S2 | It does **not** draw from the shared `random.Random`. Adding decoration does not move a single monster, book or chest: old seeds give the same adventure as before. |
| S3 | One generator **per room**: `random.Random(f"{seed}:decor:{zone_id}")`; corridors use `"{seed}:decor:corridor:{zone_id}"`, water `"{seed}:decor:water:{zone_id}"`. A string seed is hashed with SHA-512 by Python, so it is stable across runs and machines (not affected by `PYTHONHASHSEED`). A change in one room does not change the others. |
| S4 | Fixed order everywhere: rulesets by file name, rooms by zone id, items in the order of the ruleset, cells sorted by `(y, x)`, sides `n, e, s, w`. Never iterate a `set`, never use `hash()`, time or directory order. |
| S5 | The `decor` rule decides nothing random. A choice inside a cell (which of the 2 blocks along a wall) uses the `crc32` hash of materials, salt `decor`. |
| S6 | Same inputs twice give a byte-identical sidecar JSON (a test checks this). |

The inputs that define the result: map `.txt`, sidecar JSON, adventure description, post-processing seed, **and the ruleset files**. Editing a ruleset changes the rooms that use it, by design. The sidecar records `postprocess.decor_rules`: a short hash of the catalog and rulesets, so a changed ruleset is visible.

## Cell classes

The map is analysed once by `mapinfo.analyse` ([placement](../placement.md)). Decoration adds:

| Class | Test |
|---|---|
| room cell | floor `.` `,` with `openness >= ROOM_OPENNESS` (5), or a room corner: next to a cell open on all 8 sides |
| corridor cell | any other floor cell of the zone |
| wall cell | `wall_sides` not empty |
| corner cell | 2 or more `wall_sides` |
| center cell | room cell with no wall side and no reserved neighbour |
| water cell | `~` only (shallow water). Deep water `w` gets no item |

A zone is everything between doors. Maps with few doors (caves, `basic` halls joined by open gaps) make big zones: the whole zone is one "room" and gets one ruleset. The `max` caps in the rulesets keep big zones from filling up.

`ROOM_OPENNESS` is the shared constant in `postprocess/mapinfo.py`, the same one monster placement uses.

## Safety rules (fixed in code)

A ruleset cannot turn these off.

**Reserved cells, never decorated:**

- `<` and the 4 cells of the staircase line kept free by the [first room](../start-room.md#where) (reuse `stair_cells()` in `postprocess/start_room.py`).
- `>`, doors `+`, and the cells right in front of a door on both sides.
- Marker cells `C M B A F`, trap cells `^`, and every cell that already has a marker (book, chest, monster, lock, key...).
- Lava `l`, trees `t` and deep water `w` (`mccommon.grid.NO_ITEMS`). Shallow water `~` only for items with slot `water`.
- One `decor` marker per cell and slot (a cell can have a floor item and a ceiling item).

**Blocking items** (with the default export scale 2 and interior height 3, see [exporter](../../architecture/exporter.md)). Post-processing chooses cells only. The `decor` rule maps a cell to blocks with the export scale (`cell_blocks` in `rules/base.py`).

| # | Rule |
|---|---|
| P1 | A blocking item goes only on a room wall cell, on the blocks against the wall (2 at scale 2). The other half of the cell stays free. |
| P2 | No blocking item on the critical path `<` → `>` (`MapInfo.path`). |
| P3 | No two blocking items on neighbouring cells (8 neighbours). |
| P4 | After placing, re-run a reachability walk (the BFS of `mapinfo` / `mccommon.grid`) with blocking items as walls. The full [checks](../checks.md) are not built yet. If a cell became unreachable, drop the last blocking item of that room and check again. |
| P5 | Ceiling items go on the top air block (y = 2 above the floor at interior height 3), never under a ceiling light (`palette.light`) or open sky. The exporter chooses lights after post-processing, so the `decor` rule enforces P5: a ceiling item goes only where the block above has role `ceiling`. |
| P6 | Items that slow the player (cobweb on the floor) only on corner cells off the critical path. |
| P7 | No item that hurts: no campfire, magma, sweet berry bush, cactus, wither rose, powder snow, standing dripstone. |

## Adventure description

Optional section of the [adventure description](../adventure-description.md) (schema: `decoration`).

```yaml
decoration:
  amount: some          # none | few | some | many. Default: some
  rooms: [library]      # optional: only these generic moods (default: all)
```

`amount` scales every count: `none` 0, `few` 0.5, `some` 1, `many` 1.5 (rounded up, `max` still applies). `amount: none` turns decoration off.

## Tests

`tests/test_decoration.py`:

- Same inputs twice: identical sidecar JSON.
- Adding decoration does not change the first room or monster markers for a given seed.
- Different seed: at least one `decor` marker differs on a sample map.
- No `decor` marker on a reserved cell; every walkable cell stays reachable with blocking items as walls.
- No blocking item on `MapInfo.path`; no two blocking items next to each other.
- Every default ruleset and the catalog pass the schema; a broken ruleset fails with its file name.
- A new ruleset file in the folder is used without code changes (fixture ruleset in `tests/`).
