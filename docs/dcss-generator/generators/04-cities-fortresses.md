# 04 - Cities and fortresses

[↑ Generators](index.md)

## Chaotic city (`dgn-layouts.cc: dgn_build_chaotic_city_level`)

Floor everywhere, then N wall boxes (`_box_room`) with hollow interiors and random doors, sometimes overlapping. Sometimes an octagon or a chequerboard. Simple, "ruins" feel.

## omnigrid (`omnigrid.lua`, `layout_stronghold`, `irregular_city`, `cellular_growth`)

- `omnigrid.subdivide`: **BSP**. Splits a rectangle in two with probability `subdivide_initial_chance`, which drops at each depth level (`subdivide_level_multiplier`), down to `minimum_size`.
- Each leaf is a cell with a list of borders to neighbouring cells.
- Cells are chosen as "building", "courtyard", "wall"; `render_room` draws the box and opens doors on shared borders.
- `cellular_growth`: from seeds, wall cells spread to adjacent cells by rules on neighbour groups.

## Proposed simplified version

1. Chaotic city: random boxes on floor. ~50 lines.
2. BSP: recursive split → rooms in leaves → doors on shared sides → empty leaves as squares/courtyards. Also the base for a **fortress** (add an outer wall and corner towers).

## Implemented

- `chaotic_city`: port of `dgn_build_chaotic_city_level`.
- `stronghold`: port of `layout_stronghold` and `omnigrid` (subdivide + connect). `walls=true` adds the fortress: curtain wall on the city bounds, 5×5 corner towers, 1-3 gates, open ground outside.
- Not ported yet: `regular_city`, `irregular_city`, `onion_city`, `cellular_growth`, `grid_maze` (they reuse `omnigrid`, so they are cheap now).

## Minecraft notes

Cities and fortresses work best **outdoors or in a huge cavern**: tall outer walls, roofs on buildings, open courtyards. The reader must know what is indoor and outdoor: needs an outdoor floor glyph (see [map format](../map-format.md)).
