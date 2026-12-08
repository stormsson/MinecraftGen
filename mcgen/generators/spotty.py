"""Spotty cave. Port of DCSS layout_caves (dat/des/builder/layout.des) and
spotty_map (crawl-ref/source/l-dgnbld.cc). GPL v2+."""
from __future__ import annotations

import math
import random

from ..grid import Grid
from ..legend import FLOOR, WALL

BORDER = 4
MAX_TEST_PER_ITERATION = 10

# DCSS radius_iterator(C_CIRCLE, r) covers x*x + y*y <= r:
# r=2 -> full 3x3 ("boxy"), r=1 -> plus shape.
BRUSH_BOXY = [(dx, dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
BRUSH_PLUS = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]
PROBE = [(0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (-2, 0), (2, 0), (0, -2), (0, 2)]


def _apply_circle(x: int, y: int, num: int, radius: int, fn) -> None:
    """DCSS apply_circle: call fn at num points on a circle."""
    for n in range(1, num + 1):
        rad = n * 2 * math.pi / num
        fn(x + math.floor(math.cos(rad) * radius + 0.5), y + math.floor(math.sin(rad) * radius + 0.5))


def seed_bubbles(grid: Grid, rng: random.Random, count: int) -> None:
    """DCSS spotty_stairs: small floor bubbles the caves grow from."""
    def make_floor(x, y):
        grid[x, y] = FLOOR

    for _ in range(count):
        while True:
            x = rng.randint(5, grid.width - 6)
            y = rng.randint(5, grid.height - 6)
            if grid[x, y] == WALL and grid[x + 1, y] == WALL:
                break
        grid[x, y] = FLOOR
        _apply_circle(x, y, 4, 1, make_floor)


def spotty_map(grid: Grid, rng: random.Random, iterations: int, boxy: bool,
               replace: str = WALL, fill: str = FLOOR) -> None:
    """Repeatedly pick a point within 2 cells (orthogonally) of existing floor and dig a brush there."""
    x1, y1, x2, y2 = BORDER, BORDER, grid.width - 1 - BORDER, grid.height - 1 - BORDER
    if x1 > x2 or y1 > y2:
        raise ValueError("grid too small for spotty_map")
    brush = BRUSH_BOXY if boxy else BRUSH_PLUS
    sanity, max_sanity = 0, iterations * MAX_TEST_PER_ITERATION
    for _ in range(iterations):
        while True:
            sanity += 1
            if sanity > max_sanity:
                return
            x, y = rng.randint(x1, x2), rng.randint(y1, y2)
            if not all(grid[x + dx, y + dy] == replace for dx, dy in PROBE):
                break
        for dx, dy in brush:
            if grid[x + dx, y + dy] == replace:
                grid[x + dx, y + dy] = fill


def generate(width: int, height: int, rng: random.Random, iterations: int | None = None,
             boxy: bool | None = None, bubbles: int = 3) -> Grid:
    """layout_caves, "normal branch" settings: boxy coin flip, 300 + random(750 or 1500) iterations."""
    grid = Grid(width, height, WALL)
    seed_bubbles(grid, rng, bubbles)
    if boxy is None:
        boxy = rng.random() < 0.5
    if iterations is None:
        iterations = 300 + rng.randrange(750 if boxy else 1500)
    spotty_map(grid, rng, iterations, boxy)
    return grid


MIN_AREA_PCT = 15.0  # minimum_map_area.OPEN_CAVES
