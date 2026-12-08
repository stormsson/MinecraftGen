# Map format

[↑ DCSS generator](index.md)

The format is set by [ADR 0002 - Map format: ASCII grid](../architecture/decisions/0002-map-format-ascii.md): **one `.txt` per level, DCSS-style ASCII grid**. This page only proposes extensions for the DCSS generators. Each glyph, once implemented, is added to the ADR 0002 legend, which stays the single source of truth.

## Extensions

| Glyph | Meaning | Introduced at step ([roadmap](roadmap.md)) |
|---|---|---|
| `,` | outdoor floor (no ceiling) | 5 - cities (**implemented**, in ADR 0002) |
| `~` | shallow water (1 block) | 6 (**implemented**, in ADR 0002) |
| `w` | deep water | 6 (**implemented**, in ADR 0002) |
| `l` | lava | 6 (**implemented**, in ADR 0002) |
| `t` | tree / blocking vegetation | 7 (**implemented**, in ADR 0002) |
| `@` | exit of a prefab (prefab files only, never in final maps) | 8 (**implemented**, see [prefabs](prefabs.md)) |
| `C` `M` `B` `A` `F` | markers on walkable floor: chest, monster spawn, boss, altar, fountain | 8 (**implemented**, in ADR 0002) |

Markers have a fixed meaning (simplest for the reader). Other uppercase letters stay free for later markers.

Rules: rectangular grid (equal-length rows), outer border always wall or void, UTF-8, no tabs.

## Sidecar JSON (step 8, implemented)

As the ADR allows, `name.json` next to `name.txt`. The CLI writes it when prefabs were placed, or always with `--json`:

```json
{
 "generator": "basic", "seed": 4, "params": {"prefabs": 3},
 "width": 80, "height": 70,
 "entrance": [47, 59], "exit": [7, 14],
 "prefabs": [{"name": "treasure_hall", "x": 20, "y": 4, "width": 7, "height": 9,
              "transform": "hmirror+vmirror+rotate", "tags": ["treasure"]}],
 "markers": [{"glyph": "C", "kind": "chest", "x": 21, "y": 5, "prefab": "treasure_hall"}]
}
```

Coordinates are cells: x = column, y = row, origin top-left (same as the grid). `x`/`y`/`width`/`height` of a prefab are its bounding box after rotation. Everything here can be rebuilt from the `.txt` except prefab names and tags: the reader or the MCP uses them for content ("the boss room is at...").

### Schema and validation

The sidecar shape is fixed by a JSON Schema, `mccommon/schema/sidecar.schema.json` (loader and validator: `mccommon/sidecar.py`). It covers the generator fields above, the `postprocess` block, `height_file`, and every marker `kind` the code writes or reads: one shape per kind, so an unknown kind, a negative `x`/`y`, a lock without `color` or a puzzle without `chest` is an error. The top level stays open (extra keys allowed); markers are strict, except `puzzle` (type-specific extras allowed).

- `sidecar_version`: integer, current `1`. Post-processing writes it; files without it (mcgen output, hand-written fixtures) count as version 1. A newer version than the program knows is an error.
- `postprocess` validates the sidecar before writing it: on problems it prints them (path and message, e.g. `markers/3 (lock at 6, 2): 'color' is a required property`) and writes nothing.
- `mcexport` validates every sidecar it reads and stops with an error on problems. jsonschema is optional for the exporter: without it, it prints `warning: jsonschema not installed: sidecar not validated` once and goes on.
- A new marker kind or field needs a schema change; `tests/test_sidecar_schema.py` checks every example and fixture sidecar and a post-processing run against it.

## Height file

The exporter reads `name.height.txt` (or the file named by `height_file` in the `.json`): same grid size, one digit 0-9 per cell, the floor height offset (`mccommon/mapread.py`). No generator writes one yet. The DCSS heightmaps (swamp, shoals) are only thresholds to pick water, ground or trees; their values are not terrain elevation, so exporting them would mislead the reader. If we want relief, the reader can derive it (e.g. ground rises with distance from water) or a later generator can produce a real elevation map.

## Left to the reader (not in the file)

Cell → block scale, wall and ceiling height, block palette (theme), world origin coordinates.
