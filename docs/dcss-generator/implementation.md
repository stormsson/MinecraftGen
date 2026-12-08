# Implementation

[↑ DCSS generator](index.md)

Python package `mcgen` (repo root). Standard library only, Python 3.11+. GPL v2+ (DCSS ports).

## Layout

| Path | Content |
|---|---|
| `mcgen/legend.py` | glyphs ([ADR 0002](../architecture/decisions/0002-map-format-ascii.md)) |
| `mcgen/grid.py` | `Grid`: 2D char grid, x = column, y = row, origin top-left |
| `mcgen/mapio.py` | `write_map` / `read_map` for the `.txt` format, with validation |
| `mcgen/rand.py` | DCSS random helpers (`random2`, `one_chance_in`, `x_chance_in_y`, weighted choice…) |
| `mcgen/carve.py` | shared primitives: `fill_rect`, `make_box`, `make_box_doors`, `dig_path` / `join_the_dots`, `backtrack_maze` |
| `mcgen/post.py` | zones (flood fill), `fill_small_zones`, connectivity, floor %, `open_diagonals`, `fix_doors`, `bridge_zones`, stairs (double BFS), `trim_walls` |
| `mcgen/extras.py` | water/lava ports: `place_pool`, `many_pools`, `build_river`, `build_lake`, `builder_extras`, `diamond_rooms`, `add_pools`, `widen_paths`, `remove_isolated_glyphs` |
| `mcgen/noise.py` | simplex (port of `perlin.cc`) and Worley (port of `worley.cc`) noise, plus `procedural.lua` combinators: `border`, `distance`, `distort`, `minmax_map` |
| `mcgen/omnigrid.py` | port of DCSS `omnigrid.lua`: BSP `subdivide` into cells with shared borders, `connect` groups by weighted picks |
| `mcgen/prefab.py` | prefabs (DCSS minivaults): `.des` subset parser, `SUBST`, mirror/rotate, placement (`_find_minivault_place`), exits linked by `join_the_dots` |
| `mcgen/prefabs/*.des` | prefab library, see [prefabs](prefabs.md) |
| `mcgen/pipeline.py` | `generate(name, seed, ...)`: generator → prefabs → open diagonals → fix doors → bridge zones cut by liquid → keep largest zone → validate (retry up to 50) → stairs → trim |
| `mcgen/preview.py` | PNG preview, no dependencies |
| `mcgen/generators/` | one module per generator, registered in `__init__.py` |
| `tests/` | `unittest` tests |
| `examples/` | sample maps for the reader |

## Usage

From the repo root, with `.venv` active:

```
pip install -e .
python -m mcgen --gen spotty --seed 42 --out maps/spotty_42.txt --png
python -m mcgen --gen spotty --seed 42 --param boxy=false --param iterations=1200 --print
python -m mcgen --gen roguey --seed 7 --param rows=3 --param cols=4 --out maps/roguey_7.txt --png
python -m mcgen --gen basic --seed 7 --out maps/basic_7.txt --png
python -m mcgen --gen delve --seed 7 --param preset=twisted --out maps/delve_7.txt --png
python -m mcgen --gen cellular --seed 7 --param fill=0.48 --out maps/cellular_7.txt --png
python -m mcgen --gen chaotic_city --seed 7 --param market=true --out maps/city_7.txt --png
python -m mcgen --gen stronghold --seed 7 --param walls=true --out maps/fortress_7.txt --png
python -m mcgen --gen basic --seed 9 --param depth=15 --out maps/basic_lava.txt --png
python -m mcgen --gen cave_pools --seed 7 --param liquid=water --out maps/pools_7.txt --png
python -m mcgen --gen noise_cave --seed 7 --param secondary=cavern --out maps/noise_7.txt --png
python -m mcgen --gen forest --seed 7 --out maps/forest_7.txt --png
python -m mcgen --gen swamp --seed 7 --out maps/swamp_7.txt --png
python -m mcgen --gen maze --seed 7 --param rooms=6 --param braid_fraction=0.3 --out maps/maze_7.txt --png
python -m mcgen --list-prefabs
python -m mcgen --gen basic --seed 7 --prefabs 3 --out maps/basic_7.txt --png        # also writes basic_7.json
python -m mcgen --gen maze --seed 7 --prefabs 1 --prefab-tags boss --out maps/boss_7.txt --png
python -m mcgen --gen forest --seed 7 --prefab altar_shrine,treasure_hall --out maps/forest_7.txt --png
python -m unittest
```

`maps/` is git-ignored. Same seed + same params = same map.

## Map conventions

- Default size 80×70 (DCSS).
- After generation, walls not touching floor (8 directions) become ` ` (void), so the reader only builds the shell. `--no-trim` keeps solid `#`.
- Deep water `w` and lava `l` never count as a path. If a river or lake cuts off an area of 20+ cells, the pipeline builds the shortest bridge: deep water on it becomes `~`, lava becomes `.`.
- Walls next to any liquid are kept, so water and lava are always contained.
- Cut-off pockets are filled with the map's own fill (rock, or trees in `forest`/`swamp`).
- `,` is floor under open sky (no ceiling), `.` is indoor floor.
- Exactly one `<` (entrance) and one `>` (exit), placed far apart.
- No two floor cells touch only at a corner: one wall of the 2×2 block is opened, because diagonal moves don't work in Minecraft.
- A `+` door always sits between two opposite walls, so a Minecraft door has a frame. Other doors become floor.
- Markers `C` `M` `B` `A` `F` are walkable floor with content; they come only from prefabs. Stairs are never placed inside a prefab. If a prefab ends up cut off, the attempt is retried.
- Same seed without prefab options gives the same map as before step 8.

## Status

| Step ([roadmap](roadmap.md)) | Status |
|---|---|
| 0 - Foundations | done |
| 1 - Spotty cave (`spotty`) | done: port of `layout_caves` + `spotty_map`; params `iterations`, `boxy`, `bubbles` |
| 2 - Rooms and corridors | done: `roguey` (port of `layout_roguey`; params `rows`, `cols`, `depth`) and `basic` (port of `dgn_build_basic_level`; param `depth`). Water/lava parts (diamond rooms, lakes, rivers) wait for step 6 |
| 3 - Maze | done: `maze` (backtracker from DCSS `dig_maze`, extra wall cuts and doors as in `layout_grid_maze`, optional rooms). Params `rooms`, `room_min`, `room_max`, `braid_fraction` (0-1, dead ends removed), `loops` (chance of extra openings), `doors` |
| 4 - Advanced caves | done: `delve` (port of `dgn-delve.cc`; presets `twisted` = `layout_twisted_cavern`, `spider` = `layout_spider_delve`; params `ngb_min`, `ngb_max`, `connchance`, `cellnum`, `top`) and `cellular` (classic 4-5 automaton; params `fill`, `iterations`, `open_iterations`) |
| 5 - Cities and fortresses | done: `chaotic_city` (port of `dgn_build_chaotic_city_level`; params `boxes`, `market`) and `stronghold` (port of `layout_stronghold` on omnigrid; params `min_cell`, `walls`). `walls=true` adds a curtain wall, corner towers and gates (ours, not DCSS). Streets and courtyards are `,` |
| 6 - Water and lava | done: `basic` now has DCSS diamond rooms, liquid big rooms and `_builder_extras` (rivers, lakes, many pools; more often with higher `depth`, `extras=false` turns them off); new `cave_pools` (port of `layout_cave_pools`; params `depth`, `liquid` = none/water/lava, `pool_size`) |
| 7 - Noise and nature | done: `noise_cave` (port of `layout_layer_cave`; params `primary` = twisty/angular, `secondary` = none/blobs/angular_rooms/cavern), `forest` (port of `layout_twisted_forest`; params `branch` = forest (outdoor, tree fill) / dungeon (underground, rock fill), `depth`, `streams`), `swamp` (port of `dgn_build_swamp_level`; param `depth` 1-4). No height file: see [map format](map-format.md) |
| 8 - Prefabs | done: `prefab.py` + 6 prefabs (`treasure_closet`, `treasure_hall`, `boss_arena`, `altar_shrine`, `fountain_court`, `monster_den`). Works with every generator. Options `prefabs=N`, `prefab=a,b`, `prefab_tags=boss,...` (CLI `--prefabs`, `--prefab`, `--prefab-tags`). Sidecar JSON. See [prefabs](prefabs.md) |
| 9+ | todo |
