# 06 - Vaults and prefabs

[↑ Generators](index.md)

The core of DCSS content: thousands of hand-made maps in `dat/des/`.

## `.des` format (summary)

```
NAME:   unique_name
DEPTH:  D:4-10, Lair
WEIGHT: 10
ORIENT: float          # float = anywhere; encompass = whole level; north/south... = on the edge
TAGS:   no_monster_gen transparent
SUBST:  ? = x.         # each ? becomes x or . at random
NSUBST: 1 = 1:2 / *:.  # substitutions with counts
MONS:   orc warrior / orc priest
ITEM:   any weapon
KFEAT:  T = fountain
MAP
xxxxx@xxxxx
x....+....x
x.1..T..1.x
xxxxxxxxxxx
ENDMAP
```

`@` marks attach points to the rest of the level. Lua inside `{{ }}` for arbitrary logic.

## Placement (`dungeon.cc`)

- Primary vault (sometimes the whole level).
- Then *chance vaults*, *minivaults* (`ORIENT: float`), extra vaults: find a free area (not masked by other vaults), stamp the grid, link the `@` points to the rest with corridors.
- Random rotations and mirrors, unless tagged `no_rotate`, `no_hmirror`, etc.

## hyper / hypervaults engine (`hyper_*.lua`, `v_*.lua`)

"Attached rooms" generator:

1. Paint a base area (floor/wall).
2. Loop: pick a room type (code or tagged vault), find an attach point on an existing wall (`anchor_wall`), check space on a *usage grid*, place it, open a door.
3. Strategies: `primary`, `open`, `closed`, `random`; vetoes on direction/depth (see mazes).

## Proposed simplified version

1. **Stamp**: our own prefab files in the same ASCII format, with `@` attach points and simple `SUBST`. Rotation/mirror.
2. **Placement**: inside existing layouts, on an all-wall or all-floor area, then `join_the_dots` from the `@` points.
3. **Hyper**: only later, once prefabs exist.

## Implemented (step 8)

Simplified port in `mcgen/prefab.py`, guide in [prefabs](../prefabs.md):

- Format: `.des` subset (`NAME`, `TAGS`, `WEIGHT`, `SUBST`, `MAP`/`ENDMAP`). No `NSUBST`, `MONS`, `ITEM`, Lua: content is fixed markers (`C` `M` `B` `A` `F`).
- Placement: minivault rules of `_find_minivault_place` (600 random tries, margin 4, may overwrite floor/wall/door/shallow water, never deep water/lava/stairs, not next to another prefab, must cover at least one open cell).
- Random hmirror / vmirror / rotate unless `no_hmirror` / `no_vmirror` / `no_rotate`.
- Exits: `@` cells, or `_pick_float_exits` if the prefab has none. Each exit is joined to the nearest open cell outside any prefab (shortest path).
- Not done: `ORIENT` (only float), primary/encompass vaults, hypervaults (step 10), NBT structures.

## Minecraft notes

Prefabs are the right place for "adventure" content (boss room, treasure, altar). They can also reference a Minecraft NBT structure instead of a grid: a marker glyph (e.g. `S` + id) and the reader places the structure.
