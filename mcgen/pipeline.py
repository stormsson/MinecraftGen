"""generate -> prefabs -> zonify -> validate (retry) -> stairs -> trim walls."""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field

from . import post, prefab
from .generators import GENERATORS
from .grid import Grid
from .legend import MARKERS, WALL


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
    prefabs: list[prefab.Placement] = field(default_factory=list)

    @property
    def markers(self) -> list[dict]:
        return prefab.markers(self.grid)

    def _owner(self, x: int, y: int) -> str | None:
        for p in self.prefabs:
            if p.x <= x < p.x + p.width and p.y <= y < p.y + p.height:
                return p.name
        return None

    def sidecar(self) -> dict:
        """JSON sidecar content (optional companion of the .txt map, ADR 0002)."""
        return {
            "generator": self.generator, "seed": self.seed, "params": self.params,
            "width": self.grid.width, "height": self.grid.height,
            "entrance": list(self.entrance), "exit": list(self.exit),
            "prefabs": [{"name": p.name, "x": p.x, "y": p.y, "width": p.width, "height": p.height,
                         "transform": p.transform, "tags": p.tags} for p in self.prefabs],
            "markers": [dict(m, prefab=self._owner(m["x"], m["y"])) for m in self.markers],
        }


class GenerationError(RuntimeError):
    pass


def _marker_counts(grid: Grid) -> Counter:
    return Counter(ch for row in grid.cells for ch in row if ch in MARKERS)


def generate(name: str, seed: int, width: int = 80, height: int = 70,
             max_tries: int = 50, trim: bool = True, **params) -> Result:
    """Extra params (not passed to the generator):
    prefabs=N (random prefabs), prefab="a,b" (named prefabs), prefab_tags="boss,treasure" (filter)."""
    if name not in GENERATORS:
        raise KeyError(f"unknown generator {name!r}; available: {', '.join(sorted(GENERATORS))}")
    gen = GENERATORS[name]
    all_params = dict(params)
    n_prefabs = int(params.pop("prefabs", 0))
    names = str(params.pop("prefab", ""))
    tags = str(params.pop("prefab_tags", ""))
    master = random.Random(seed)
    for attempt in range(1, max_tries + 1):
        attempt_seed = master.getrandbits(32)
        rng = random.Random(attempt_seed)
        grid = gen.generate(width, height, rng, **params)
        mask: set = set()
        placed = []
        if n_prefabs or names:
            wanted = prefab.choose(rng, n_prefabs, names, tags)
            for p in wanted:
                pl = prefab.stamp(grid, p, rng, mask)
                if pl is None:
                    break
                placed.append(pl)
            if len(placed) < len(wanted):
                continue  # no room for every prefab: next attempt
        stamped = _marker_counts(grid)
        post.open_diagonals(grid)
        post.fix_doors(grid)
        post.bridge_zones(grid)
        post.fill_small_zones(grid, keep=1, fill=getattr(grid, "fill", WALL))
        pct = post.floor_pct(grid)
        if pct <= gen.MIN_AREA_PCT or not post.is_connected(grid):
            continue
        if _marker_counts(grid) != stamped:
            continue  # a prefab was cut off and filled
        entrance, exit_ = post.place_stairs(grid, rng, exclude=mask)
        if trim:
            post.trim_walls(grid)
        return Result(grid, name, seed, attempt, attempt_seed, all_params, entrance, exit_, pct, placed)
    raise GenerationError(f"{name}: no valid map after {max_tries} tries (seed {seed})")
