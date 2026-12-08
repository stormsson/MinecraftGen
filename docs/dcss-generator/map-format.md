# Map format

[↑ DCSS generator](index.md)

The format is set by [ADR 0002 - Map format: ASCII grid](../architecture/decisions/0002-map-format-ascii.md): **one `.txt` per level, DCSS-style ASCII grid**. This page only proposes extensions for the DCSS generators. Each glyph, once implemented, is added to the ADR 0002 legend, which stays the single source of truth.

## Proposed extensions (draft)

| Glyph | Meaning | Introduced at step ([roadmap](roadmap.md)) |
|---|---|---|
| `,` | outdoor floor (no ceiling) | 5 - cities (**implemented**, in ADR 0002) |
| `~` | shallow water (1 block) | 6 (**implemented**, in ADR 0002) |
| `w` | deep water | 6 (**implemented**, in ADR 0002) |
| `l` | lava | 6 (**implemented**, in ADR 0002) |
| `t` | tree / blocking vegetation | 7 (**implemented**, in ADR 0002) |
| `@` | attach point (prefabs only, never in final maps) | 8 |
| free `A`-`Z` | content markers (NBT prefab, monster, chest), meaning defined in the sidecar JSON | 8 |

Rules: rectangular grid (equal-length rows), outer border always wall or void, UTF-8, no tabs.

## Optional metadata (from step 7-8)

As the ADR allows, a `name.json` next to `name.txt`, only when needed:

```json
{
  "generator": "delve",
  "seed": 1234,
  "params": {"ngb_min": 3, "ngb_max": 3},
  "markers": {"A": {"type": "structure", "id": "boss_room"}},
  "height_file": "name.height.txt"
}
```

`name.height.txt` (optional): same grid, one digit `0-9` per cell = floor height offset. For caves and nature.

**Status (step 7):** not implemented. The DCSS heightmaps (swamp, shoals) are only thresholds to pick water, ground or trees; their values are not terrain elevation, so exporting them would mislead the reader. If we want relief, the reader can derive it (e.g. ground rises with distance from water) or a later generator can produce a real elevation map.

## Left to the reader (not in the file)

Cell → block scale, wall and ceiling height, block palette (theme), world origin coordinates.
