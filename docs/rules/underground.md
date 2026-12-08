# Rule: underground

[↑ Rules](index.md)

Builds the dungeon below the surface and adds a staircase from the surface down to the entrance `<`.

## Requirement

| # | Requirement |
|---|---|
| U1 | A dungeon that needs to be underground is built below the surface, with `cover` blocks of ground above its top (default 2, the block under the player's feet included). |
| U2 | **Auto**: a map is underground when it has no open-sky cells (`,` floors, trees). Override with `export.underground`: `"auto"`, `true`, `false`. |
| U3 | A straight **staircase** climbs from the `<` floor to the surface, one block up per block, with 3 blocks of headroom. It goes towards the side of `<` with the most open floor, so the first steps stand inside the room. |
| U4 | Before any block is placed, the exporter **verifies the whole dungeon fits**: the bottom is above the world floor (`export.world_min_y`, default -64), and the ground between the dungeon top and the surface is solid (no air, cave air, water or lava: caves, lakes, valleys). |
| U5 | On failure nothing is built, the forceload is removed, and chat says why. |

## How

- `transform`: moves the model down by `top + 1 + cover`, sets `model.anchor_y`, then carves the stairs (`minecraft:stone_brick_stairs`, `stone_bricks` support under steps that stand in open room).
- `on_check`: runs in `mcgen:<id>/rules/check`, at the origin marker, after the area is loaded and before part 1.
  - Ground test: every 4th column of the footprint (plus the last row and column), every y from the dungeon top to the surface. A hit sets score `#<id>.fail mcgen` to 2.
  - World floor test: reads the marker's `Pos[1]`. Too low sets the score to 1.
  - Any non-zero score calls `mcgen:<id>/abort`.
- The `start_teleport` plate still works: it teleports to the `<` destination marker, underground.
- Use a world with enough depth. A default superflat world has only 3 blocks of ground: use a deep preset such as `minecraft:bedrock,50*minecraft:stone,3*minecraft:dirt,minecraft:grass_block` and set `export.ground` to match, so reset restores the right layers.

## Tested

roguey_1 in a deep superflat world (surface y -10): 6 steps from y -10 down to the `<` floor at y -16, materials rule applied, check passed.
