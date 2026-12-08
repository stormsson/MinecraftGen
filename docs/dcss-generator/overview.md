# Overview: how DCSS generates a level

[↑ DCSS generator](index.md)

## Concepts

- **2D grid** of 80×70 cells (`GXM`, `GYM` in `defines.h`). Each cell has a *feature* (wall, floor, water, door, stairs…). No height, except temporary heightmaps (Shoals, Swamp).
- **Map / vault**: everything is a "map" defined in `.des` files (`dat/des/**`). Procedural layouts are maps too, with `ORIENT: encompass` (they fill the whole level) and the `layout` tag; their body is Lua code instead of an ASCII grid.
- **Glyphs**: the ASCII grid uses fixed characters: `x` rock, `c` stone, `v` metal, `b` crystal, `.` floor, `+` door, `w`/`W` deep/shallow water, `l` lava, `t` tree, `{ } ( ) [ ]` stairs, `@` attach point, `0-9` monsters, `d-k` items. Generators work on glyphs first; glyphs become features at the end.
- **Tags and weight**: `DEPTH` (branches/levels), `WEIGHT`, `TAGS` decide which map is used where. This is a *weighted selection* system, separate from the algorithms.

## Pipeline (`dungeon.cc`)

1. `_builder_normal()`: picks a primary vault. If the level has no fixed vault, it picks a map tagged `layout` (`random_map_for_tag("layout")`) and runs its Lua.
2. The layout writes glyphs to the grid, then `theme.*` swaps generic glyphs for branch-specific ones (e.g. stone walls in Dis).
3. `_build_dungeon_level()` then places, in order: branch entrances, *chance vaults*, *minivaults*, extra vaults, ruination (`_ruin_level`), uniques, traps, transporters.
4. `_dgn_verify_connectivity()`: if the level is not fully connected, **veto** and rebuild from scratch.
5. Monsters, items, wall and stair fixes.

Idea worth copying: **base layout + vault stamps + validation with retry**.

## Key files

| File | Role |
|---|---|
| `crawl-ref/source/dungeon.cc` | orchestration, vault placement, connectivity |
| `crawl-ref/source/dgn-layouts.cc` | classic C++ layouts: basic, bigger room, chaotic city, rivers, lakes |
| `crawl-ref/source/dgn-delve.cc` | `delve`: twisty caves by cellular growth |
| `crawl-ref/source/dgn-irregular-box.cc` | rectangular rooms with irregular walls |
| `crawl-ref/source/dgn-height.cc`, `dgn-swamp.cc`, `dgn-shoals.cc` | island heightmaps, swamp, coast |
| `crawl-ref/source/dgn-proclayouts.cc` | function-based layouts (noise, Worley, Abyss) |
| `crawl-ref/source/l-dgnbld.cc` | primitives exposed to Lua: `fill_area`, `make_box`, `join_the_dots`, `spotty_map`, `smear_map`, `widen_paths`, `delve`, `add_pools`… |
| `dat/des/builder/layout*.des` | layout definitions (Lua) |
| `dat/dlua/layout/*.lua` | Lua libraries: `procedural`, `omnigrid`, `zonify`, `hyper`, `geoelf`, `theme` |
| `dat/dlua/v_*.lua` | "hypervaults" engine of the Vaults branch |
| `dat/des/{variable,serial,branches,portals,...}` | hand-made vaults (ASCII prefabs) |

## License

DCSS is GPL v2+. Decision: this project will be GPL, so algorithms and code can be ported directly. For now it is local, private use only.
