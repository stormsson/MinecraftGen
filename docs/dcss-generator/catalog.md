# Generator catalog

[↑ DCSS generator](index.md)

All layouts tagged `layout` in `dat/des/builder/`, plus the C++ builders. "Port" = estimated effort for a simplified Python version (1 easy, 5 hard).

| Layout | Family | Where in DCSS | Algorithm in short | Port |
|---|---|---|---|---|
| `layout_basic` | Classic rooms | D, Crypt, Depths | random trails + rectangular rooms + `join_the_dots` between stairs | 2 |
| `layout_roguey` | Classic rooms | D:9+, Lair | 3×3 grid of rooms, maze corridors (backtracker) | 2 |
| `layout_rooms` | Classic rooms | D, Elf, Crypt | overlapping rooms with doors | 2 |
| `layout_bigger_room` | Classic rooms | D:9+, Lair | one big hall, sometimes chequerboard | 1 |
| `layout_cross`, `layout_big_octagon`, `layout_forbidden_donut` | Shapes | D:9+, Depths | central geometric shape + fill | 1 |
| `layout_twisted_cavern` | Caves | D:4+, Depths | `delve(3,3,…)`: cell-by-cell growth with neighbour constraints | 2 |
| `layout_twisted_cross/circle`, `spider_delve`, `cocytus_delve` | Caves | Depths, Zot, Spider | 4 quadrants with different delve settings | 3 |
| `layout_caves` | Caves | Orc, Slime | `spotty_map` (blotchy random walk) + `zonify` | 1 |
| `layout_layer_cave`, `layout_cave_shapes` | Caves (noise) | D:4+, Lair, Snake | thresholded simplex/Worley + border, 2 passes | 3 |
| `layout_cave_pods`, `chambers`, `cave_town` | Caves + rooms | Lair, Snake, Spider | `hyper` engine with cave rooms | 4 |
| `layout_cave_pools`, `honeycomb` | Caves + water | D:4+, Snake | cave + `add_pools` | 2 |
| `layout_chaotic_city` | Cities | Lair, Crypt | many overlapping boxes (`_box_room`) with doors | 2 |
| `layout_regular_city` | Cities | Lair, Crypt, Dis | regular grid of buildings | 2 |
| `layout_stronghold`, `irregular_city`, `onion_city` | Cities / fortresses | D:9+, Elf, Pan | `omnigrid.subdivide` (BSP) + rooms with doors | 3 |
| `layout_subdivisions`, `jigsaw`, `overlapping_boxes` | Cities | Dis | recursive subdivision / overlapping boxes | 3 |
| `layout_cellular_growth`, `gridville`, `gridlike` | Cellular grids | Lair, Zot, Pan | `omnigrid` + automaton growing groups of wall cells | 4 |
| `layout_*_grid`, `grid_shapes`, `grid_maze` | Grids | Lair, Snake, Tar | `hyper` + grid floor plans | 3 |
| `layout_hall_layers`, `onion`, `catacombs`, `cathedral_of_symmetry`, `concentric_octagons` | Halls | Lair, Snake, Crypt, Zot | concentric rings of shapes (circle, octagon…), symmetry | 3 |
| `layout_loops_ring/cross/corners` | Loops | D, Elf | ring corridors + attached rooms | 3 |
| `layout_geoelf_*` | Geometric | Elf | grid of geometric rooms + diagonal corridors | 4 |
| `layout_vaults_*` (ring, omnibox, omnicross, omnigrid, quadrants, big_cross, big_room, chaotic_city) | Hypervaults | Vaults | painted base area + rooms/vaults attached to walls | 4 |
| `layout_vaults_maze`, `maze_snakey`, `maze_bifur` | Mazes | Vaults | seed room, then chained rooms with a direction veto | 4 |
| `layout_twisted_forest` | Nature | Forest | Worley for walls, distorted simplex for streams, lakes | 3 |
| `layout_basic_swamp` | Nature (heightmap) | Swamp | islands on a heightmap → water / floor / mangroves | 2 |
| `layout_shoals` | Nature (heightmap) | Shoals | islands + cliffs + smoothing + deep water at edges | 3 |
| `layout_falls_marsh`, `ice_bergs`, `gehenna_*`, `cocytus_*` | Nature / hells | Swamp, Geh, Coc | noise + lava/water | 3 |
| `layout_pan_divisions_*` | Composite | Pan | layout split into quadrants filled by sub-maps | 3 |
| Abyss (`abyss.cc`, `dgn-proclayouts.cc`) | Endless procedural | Abyss | composable layout functions (Worley, noise, columns) evaluated per cell | 5 |

## Shared primitives

Useful to every generator, implement once:

- `fill_area`, `make_box`, `make_box_doors`, `make_irregular_box`, `make_circle`, `octa_room`
- `join_the_dots`: corridor between two points
- `spotty_map`, `smear_map`: random walks for caves
- `widen_paths`, `remove_isolated_glyphs`
- `zonify`: flood fill, keep the N largest zones, fill the rest
- `subst` / `theme`: glyph substitution at the end
- validation: `minimum_map_area`, connectivity, retry
