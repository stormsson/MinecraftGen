# Output

[↑ Post-processing](index.md)

Post-processing writes **only** the sidecar JSON. The `.txt` grid is copied unchanged. The exporter and the rules read the markers through `ctx.markers`.

## Marker shape

Same list as today ([map format](../dcss-generator/map-format.md#sidecar-json-step-8-implemented)). One entry per tool instance: `kind`, cell `x`, `y`, then tool parameters. New common fields:

| Field | Meaning |
|---|---|
| `id` | unique in the dungeon; lets other markers refer to it |
| `source` | id of the item in the adventure description that asked for it |
| `glyph` | kept when the marker fills an existing `C M B A F` anchor |
| `prefab` | kept from the anchor, if any |

## Schema

Every marker kind and its fields are listed in `mccommon/schema/sidecar.schema.json` (see [map format: schema and validation](../dcss-generator/map-format.md#schema-and-validation)). Post-processing writes `"sidecar_version": 1` first, and validates the sidecar before writing: a sidecar that does not match is an error and nothing is written. The exporter validates it again when it reads it.

Kinds today: glyph anchors `chest`, `mob`, `boss`, `altar`, `fountain` (mcgen); `chest`, `book`, `furnace`, `crafting_table` (objects rule), `monster`, `decor`, `exit`, `lock`, `key`, `puzzle` (post-processing; a `puzzle` also lists its footprint in `cells`); `trap` (written by hand or by later tools). The example below is the design sketch: `item`, `sign` and a boss with a mob are not implemented yet, and the schema rejects them until they are.

## Example

```json
{
  "generator": "basic", "seed": 4,
  "entrance": [47, 59], "exit": [7, 14],
  "postprocess": {"seed": 11, "description": "adventures/goblin_cave.yaml"},
  "markers": [
    {"kind": "lock",  "id": "door1", "x": 40, "y": 12, "color": "red", "source": "red_door"},
    {"kind": "key",   "id": "key1",  "x": 21, "y": 5,  "color": "red", "source": "red_key"},
    {"kind": "boss",  "id": "boss1", "x": 9,  "y": 16, "glyph": "B", "prefab": "boss_arena",
     "mob": "zombie", "name": "Grimtooth", "source": "goblin_king"},
    {"kind": "monster", "x": 30, "y": 22, "glyph": "M", "mob": "spider", "count": 2},
    {"kind": "item",  "x": 60, "y": 9,  "glyph": "C", "item": "bread", "count": 3, "in": "chest"},
    {"kind": "book",  "x": 44, "y": 50, "in": "lectern", "title": "Miner's diary",
     "pages": ["Day 1. The red door...", "..."], "source": "diary"},
    {"kind": "sign",  "x": 41, "y": 12, "wall": "n", "lines": ["Find the", "RED key"]}
  ]
}
```

- `postprocess` records the inputs, so the result can be rebuilt: `seed`, `description`, `title`; `attempt` when a retry passed the [checks](checks.md) (derived seed `<seed>.<attempt>`); `required`, the ids the checks must find reached (mcexport checks them again); `decor_rules`, `map_id`; `doors_added`, the passage cells the [lock placement](locks.md) turned into doors (`+` in the output grid).
- Unfilled anchors keep their current shape (`glyph`, `kind`, `x`, `y`). The rule for that kind uses its defaults.
