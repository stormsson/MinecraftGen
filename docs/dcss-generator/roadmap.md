# Implementation roadmap

[↑ DCSS generator](index.md)

Proposed order: each step yields a playable Minecraft dungeon and reuses the previous ones. Growing complexity, shared primitives first.

| # | Step | DCSS reference | New glyphs | Why here |
|---|---|---|---|---|
| 0 | **Foundations**: grid model, seeded RNG, `.txt` writer/reader, ASCII/PNG preview, `zonify`, connectivity, retry, stairs (BFS) | `zonify`, `_dgn_verify_connectivity` | `# . + < >` | everything builds on it; the MCP reader is tested on a fixed map |
| 1 | **Spotty cave** | `layout_caves` (`spotty_map`) | - | simplest generator: validates the pipeline end to end |
| 2 | **Rooms and corridors** (roguey, then basic) | `layout_roguey`, `layout_basic` | - | the classic "ancient dungeon" |
| 3 | **Maze** (backtracker + loops) | `dig_maze`, `layout_grid_maze` | - | small, reuses the cell grid from step 2 |
| 4 | **Advanced caves**: cellular automaton, `delve` | `layout_twisted_cavern` | - | cave variety from few parameters |
| 5 | **City / fortress** (overlapping boxes, then BSP) | `layout_chaotic_city`, `layout_stronghold` | `,` outdoor floor | introduces indoor/outdoor |
| 6 | **Water and lava extras**: lakes, rivers, pools | `_build_lake`, `_build_river`, `add_pools` | `~ w l` | applied on top of existing layouts |
| 7 | **Noise and nature**: noise caves, forest, heightmap swamp | `layer_cave`, `twisted_forest`, `basic_swamp` | `t` | first real height (optional file) |
| 8 | **Prefabs / vaults**: prefab format, stamping, rotations, `@` attach | `.des` minivaults | `@`, markers | "adventure" content inside layouts |
| 9 | **Composites**: quadrants with different generators, concentric halls, multi-level layouts linked by `<` `>` | `twisted_cross`, `pan_divisions`, `onion` | - | combines everything |
| 10 | **Hyper**: rooms attached to walls, hypervault maze | `hyper_*.lua`, `v_layouts.lua` | - | most complex, only worth it with many prefabs |

Out of scope for now: Abyss (map shifting while you play), full Shoals with tides, geoelf.

## Definition of done per step

- `python -m ... --gen <name> --seed N --out map.txt` writes a valid map (connected, minimum area).
- Tests: same seed → same map; 100 seeds without errors.
- The reader builds it in Minecraft with no reader changes (except new glyphs).
