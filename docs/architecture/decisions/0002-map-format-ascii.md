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
| `w` | deep water: swimmable, but never the only path between two areas |
| `l` | lava: never part of a path |
| `t` | tree (or mangrove): blocks movement. Outdoor maps (`forest`, `swamp`) use a ring of trees as their edge |

The legend grows when a generator needs it. Planned additions: [DCSS generator map format](../../dcss-generator/map-format.md).

## Consequences

- Human-readable, easy to write and test, clean git diffs.
- No metadata (seed, theme, height): if needed, add a sidecar JSON file without changing the grid.
- 2D only: the reader decides the height.
