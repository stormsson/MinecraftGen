"""generate -> zonify -> validate (retry) -> stairs -> trim walls."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import post
from .generators import GENERATORS
from .grid import Grid
from .legend import WALL


@dataclass
class Result:
    grid: Grid
    generator: str
    seed: int
    attempt: int
    attempt_seed: int
    params: dict = field(default_factory=dict)
    entrance: tuple[int, int] = (0, 0)
    exit: tuple[int, int] = (0, 0)
    floor_pct: float = 0.0


class GenerationError(RuntimeError):
    pass


def generate(name: str, seed: int, width: int = 80, height: int = 70,
             max_tries: int = 50, trim: bool = True, **params) -> Result:
    if name not in GENERATORS:
        raise KeyError(f"unknown generator {name!r}; available: {', '.join(sorted(GENERATORS))}")
    gen = GENERATORS[name]
    master = random.Random(seed)
    for attempt in range(1, max_tries + 1):
        attempt_seed = master.getrandbits(32)
        rng = random.Random(attempt_seed)
        grid = gen.generate(width, height, rng, **params)
        post.open_diagonals(grid)
        post.fix_doors(grid)
        post.bridge_zones(grid)
        post.fill_small_zones(grid, keep=1, fill=getattr(grid, "fill", WALL))
        pct = post.floor_pct(grid)
        if pct <= gen.MIN_AREA_PCT or not post.is_connected(grid):
            continue
        entrance, exit_ = post.place_stairs(grid, rng)
        if trim:
            post.trim_walls(grid)
        return Result(grid, name, seed, attempt, attempt_seed, params, entrance, exit_, pct)
    raise GenerationError(f"{name}: no valid map after {max_tries} tries (seed {seed})")
