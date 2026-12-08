# 01 - Rooms and corridors

[↑ Generators](index.md)

## layout_basic (`dgn-layouts.cc: dgn_build_basic_level`)

1. Grid full of wall.
2. Three *trails* (`_make_trail`): random walks of straight segments of length `corrlength` (2-15), with a chance to cross existing corridors. Start and end become stairs.
3. `join_the_dots` links every pair of stairs: guarantees connectivity.
4. Sometimes a *big room* or *diamond rooms*.
5. `_make_random_rooms`: N rectangular rooms (usually 5-33) placed at random; a room is valid only if it touches a corridor; doors where the edge meets floor (`_good_door_spot`).
6. `_builder_extras`: lakes, rivers, pools.

Look: long corridors and scattered rooms, very "classic dungeon".

## layout_roguey (`layout.des`)

3×3 grid of cells; one room per cell (`make_box` + `make_box_doors`), sometimes a room inside the room. Cells are linked by a *recursive backtracker* maze (`dig_maze`, step 2). Result: original Rogue style.

## Proposed simplified version

- **Roguey**: N×M grid of rooms, random spanning tree between adjacent cells + a few extra edges for loops, L-shaped corridors. ~100 lines.
- **Basic**: random non-overlapping rooms + L corridors between centres (MST on distances + 10-20% extra edges). Stairs = farthest room by BFS.

## Minecraft notes

- 1 cell = 1 block gives 1-wide corridors: too narrow. Suggested scale 2 or 3 blocks per cell, walls 4-5 high.
- Doors: `oak_door`, or empty arches. A ceiling is required for the "underground" feel.
