# 0002 - Map format: ASCII grid

[↑ Decisions](index.md)

**Status:** accepted

## Context

We need an intermediate format between generator and reader. Priority: simplicity and delivery speed.

## Decision

One `.txt` file per map: a character grid, one text line per map row, one level per file. Same approach as DCSS maps.

Initial legend:

| Char | Meaning |
|---|---|
| `#` | wall |
| `.` | floor |
| `+` | door |
| `<` | entrance / up stairs |
| `>` | exit / down stairs |
| ` ` (space) | void / solid rock |
| `,` | outdoor floor (open sky, no ceiling): streets, courtyards. Added with `chaotic_city` / `stronghold` |
| `~` | shallow water (1 block deep), walkable |
| `w` | deep water: swimmable, so reachability checks treat it as walkable. No item, marker or decoration is ever placed on it (`mccommon.grid.NO_ITEMS`) |
| `l` | lava: never part of a path |
| `t` | tree (or mangrove): blocks movement. Outdoor maps (`forest`, `swamp`) use a ring of trees as their edge |
| `C` | marker: treasure chest, on walkable floor. Placed by prefabs |
| `M` | marker: monster spawn, on walkable floor |
| `B` | marker: boss spawn, on walkable floor |
| `A` | marker: altar / shrine, on walkable floor |
| `F` | marker: fountain, on walkable floor |

The legend grows when a generator needs it. Planned additions: [DCSS generator map format](../../dcss-generator/map-format.md).

## Consequences

- Human-readable, easy to write and test, clean git diffs.
- No metadata in the grid (seed, theme, height). Maps with prefabs also get a sidecar `name.json` (generator, seed, entrance/exit, prefab rooms, markers); see [map format](../../dcss-generator/map-format.md). The `.txt` alone is still enough to build the map.
- 2D only: the reader decides the height.
