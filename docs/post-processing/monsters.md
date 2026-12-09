# Monster placement

[↑ Post-processing](index.md)

First placement tool. Code: `postprocess/monsters.py`, map analysis in `postprocess/mapinfo.py`. The [monsters rule](../rules/monsters.md) builds the result.

## Run

```
python -m postprocess examples/basic_prefabs_4.txt examples/adventures/golden_carrot.yaml --seed 1
python -m mcexport maps/basic_prefabs_4_golden_carrot.txt
```

The first command writes a copy of the map and an enriched sidecar JSON (`maps/<map>_<adventure>.txt` + `.json`, or `--out`). The input map is not changed.

## Sources

| Source in the description | Placed as |
|---|---|
| `content` entry with `tool: boss` | one mob, `count` 1, plus `boss: true`, `health`, `drops` (see [Bosses](#bosses)) |
| `content` entry with `tool: monster` | one spot, `id` and `source` = the entry id, `mob`, `count`, `name` |
| `monsters: {amount, mobs}` | `few` 3, `some` 6, `many` 10 spots; mob picked from `mobs`; count 1-2 (kids) or 1-3 |

Bosses are placed first, then the named monsters, then the filler.

## Where

1. Free `M` anchors first (the marker keeps `glyph` and `prefab`), then open floor cells (`.` or `,` with at least 5 walkable neighbours: rooms, not corridors).
2. Never within `safe_radius` (10) walk cells of `<`, never next to `>`.
3. At least `spacing` (6) cells from any other monster spot. Both options come from the `postprocess` section of `config.json` (see [inputs](inputs.md)).
4. Filler prefers cells off the main path. Named entries follow `path: main|side`, `in_room: <tag>` and `distance: close|far` (nearest or farthest third).
5. `behind: <lock>` and `before: <lock>` are hard (story order). Locks are placed first, so the test uses their markers (`story_filter`): *before L* is what the player reaches from `<` with L's doors shut and every other door open; *behind L* is the rest. `behind: red_door, before: blue_door` is one phase of the adventure. A lock that was not placed drops the constraint, with a warning. `near` is ignored with a warning.
6. A `required` entry with no cell fails the run; an optional one is skipped with a warning. Filler that does not fit gives a warning.

## Bosses

`tool: boss` entries (`mob`, `name`, `health`, `drops`) become a `monster` marker with `boss: true`:

- a free `B` anchor (boss prefab) that fits the story order first, then open floor; `distance` defaults to `far`;
- `in_room` and `path` are wishes for a boss: with no cell for them, any cell in its phase, with a warning (story order stays hard);
- `health` (1-200) and `drops`: `special_item` ids (entries with `in: drop`) and stacks, as chest stacks with their components. The [rule](../rules/monsters.md) builds the first drop only.

```json
{"kind": "monster", "id": "re_scheletro", "x": 68, "y": 29, "mob": "minecraft:skeleton", "count": 1,
 "name": "Il Re Scheletro", "boss": true, "health": 80, "drops": [{"item": "minecraft:golden_helmet", "count": 1, "components": {...}}]}
```

Same map + description + seed = same result.
