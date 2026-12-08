"""Cave with pools. Port of DCSS layout_cave_pools (dat/des/builder/layout_pools.des). GPL v2+.

A spotty cave is split into pools (add_pools); each pool becomes floor, rock, deep water or lava.
Params: depth (more depth = fewer rock pools, more liquid), liquid ("none", "water", "lava"; default
random by depth), pool_size."""
from __future__ import annotations

import random

from ..extras import add_pools, remove_isolated_glyphs, widen_paths
from ..grid import Grid
from ..legend import DEEP, FLOOR, LAVA, WALL
from ..rand import random2
from .spotty import spotty_map

MIN_AREA_PCT = 15.0  # OPEN_CAVES


def generate(width: int, height: int, rng: random.Random, depth: int = 12, liquid: str | None = None,
             pool_size: int | None = None) -> Grid:
    grid = Grid(width, height, WALL)
    grid[width // 2, height // 2] = FLOOR
    spotty_map(grid, rng, 1000, boxy=False)
    remove_isolated_glyphs(grid, rng, WALL, 100)

    contents = {FLOOR: 40, WALL: max(5, 120 - depth * 6)}
    if liquid is None:  # Depths rule: lava when deep enough, else water; "none" = main Dungeon rule
        liquid = random2(rng, 3) and ("lava" if depth - 12 >= random2(rng, 8) else "water") or "none"
    if liquid != "none":
        contents[LAVA if liquid == "lava" else DEEP] = max(10, depth * random2(rng, 100) // 100)
    add_pools(grid, rng, contents, pool_size=pool_size or 10 + random2(rng, 15))

    widen_paths(grid, rng, WALL, 30)
    remove_isolated_glyphs(grid, rng, WALL, 80)
    widen_paths(grid, rng, LAVA, 30)
    remove_isolated_glyphs(grid, rng, LAVA, 75, boxy=True)
    return grid
