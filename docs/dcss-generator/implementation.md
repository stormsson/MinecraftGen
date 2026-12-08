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
| `mcgen/post.py` | zones (flood fill), `fill_small_zones`, connectivity, floor %, `open_diagonals`, `fix_doors`, stairs (double BFS), `trim_walls` |
| `mcgen/pipeline.py` | `generate(name, seed, ...)`: generator → open diagonals → fix doors → keep largest zone → validate (retry up to 50) → stairs → trim |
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
python -m mcgen --gen maze --seed 7 --param rooms=6 --param braid_fraction=0.3 --out maps/maze_7.txt --png
python -m unittest
```

`maps/` is git-ignored. Same seed + same params = same map.

## Map conventions

- Default size 80×70 (DCSS).
- After generation, walls not touching floor (8 directions) become ` ` (void), so the reader only builds the shell. `--no-trim` keeps solid `#`.
- Exactly one `<` (entrance) and one `>` (exit), placed far apart.
- No two floor cells touch only at a corner: one wall of the 2×2 block is opened, because diagonal moves don't work in Minecraft.
- A `+` door always sits between two opposite walls, so a Minecraft door has a frame. Other doors become floor.

## Status

| Step ([roadmap](roadmap.md)) | Status |
|---|---|
| 0 - Foundations | done |
| 1 - Spotty cave (`spotty`) | done: port of `layout_caves` + `spotty_map`; params `iterations`, `boxy`, `bubbles` |
| 2 - Rooms and corridors | done: `roguey` (port of `layout_roguey`; params `rows`, `cols`, `depth`) and `basic` (port of `dgn_build_basic_level`; param `depth`). Water/lava parts (diamond rooms, lakes, rivers) wait for step 6 |
| 3 - Maze | done: `maze` (backtracker from DCSS `dig_maze`, extra wall cuts and doors as in `layout_grid_maze`, optional rooms). Params `rooms`, `room_min`, `room_max`, `braid_fraction` (0-1, dead ends removed), `loops` (chance of extra openings), `doors` |
| 4 - Advanced caves | done: `delve` (port of `dgn-delve.cc`; presets `twisted` = `layout_twisted_cavern`, `spider` = `layout_spider_delve`; params `ngb_min`, `ngb_max`, `connchance`, `cellnum`, `top`) and `cellular` (classic 4-5 automaton; params `fill`, `iterations`, `open_iterations`) |
| 5+ | todo |
