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
| `content` entry with `tool: monster` | one spot, `id` and `source` = the entry id, `mob`, `count`, `name` |
| `monsters: {amount, mobs}` | `few` 3, `some` 6, `many` 10 spots; mob picked from `mobs`; count 1-2 (kids) or 1-3 |

Named entries are placed first, then the filler.

## Where

1. Free `M` anchors first (the marker keeps `glyph` and `prefab`), then open floor cells (`.` or `,` with at least 5 walkable neighbours: rooms, not corridors).
2. Never within `safe_radius` (10) walk cells of `<`, never next to `>`.
3. At least `spacing` (6) cells from any other monster spot. Both options come from the `postprocess` section of `config.json` (see [inputs](inputs.md)).
4. Filler prefers cells off the main path. Named entries follow `path: main|side`, `in_room: <tag>` and `distance: close|far` (nearest or farthest third).
5. `near`, `behind`, `before` are ignored with a warning: they need lock placement first.
6. A `required` entry with no cell fails the run; an optional one is skipped with a warning. Filler that does not fit gives a warning.

Same map + description + seed = same result.
