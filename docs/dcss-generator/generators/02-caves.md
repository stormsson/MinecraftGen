# 02 - Caves

[↑ Generators](index.md)

## spotty_map / smear_map (`l-dgnbld.cc`, used by `layout_caves`)

Random walk: start at a point; each iteration picks a cell next to existing floor and digs a 3×3 block (or a cross if `boxy=false`). 300-2000 iterations. Then `zonify` keeps the largest zone. **The simplest of all.**

## delve (`dgn-delve.cc`, `layout_twisted_cavern`)

"Delve" algorithm (guided cellular growth):

- Start from a seed and a `store` list of candidate cells.
- Pull a random cell among the last `top` (controls how branchy it is).
- Dig only if the number of dug neighbours is between `ngb_min` and `ngb_max` (1-8), and only if it does not join two separate groups, unless a `connchance` roll succeeds.
- Continue until `cellnum` cells.

Parameters → very different shapes: `(3,3)` twisty, `(1,2)` narrow tunnels, `(3,8)` wide caverns. ~300 lines of C++, direct port.

## Noise (`layout_layer_cave`, `cave_shapes`, `procedural.lua`)

Function `f(x,y)` made of 3D simplex or Worley, plus `border` (pushes edges to wall). Threshold: `f < limit → floor`. A second pass adds or removes blob "rooms". Then `zonify`. Quick in Python with `opensimplex` or `noise`.

## Classic cellular automaton

DCSS does not use it in pure form (B5678/S45678), but it is the natural sibling of `spotty_map` and worth having: 45% random wall, 4-5 smoothing iterations.

## Proposed simplified version

Order: `spotty` → cellular automaton → `delve` → noise. All output only `#`/`.`, so they share the same post-processing.

## Implemented

- `spotty`: `spotty_map` + `layout_caves`.
- `delve`: full port of `dgn-delve.cc`, presets from `layout_twisted_cavern` and `layout_spider_delve`.
- `cellular`: classic automaton.
- `noise_cave`: `layout_layer_cave` (step 7).

## Minecraft notes

Caves suit **varying ceiling height** (e.g. height = distance to nearest wall, clamped 3-8) and floor height with light noise. This belongs to the reader stage, not the 2D map.
