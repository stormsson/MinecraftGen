"""Cellular automaton cave (classic 4-5 rule). Not in DCSS as such; sibling of spotty_map.

Params: fill (initial wall ratio), iterations, open_iterations (first N iterations also turn
cells with few walls within radius 2 into wall, which breaks up big open areas)."""
from __future__ import annotations

import random

from ..grid import Grid
from ..legend import FLOOR, WALL

MIN_AREA_PCT = 15.0  # minimum_map_area.OPEN_CAVES


def step(grid: Grid, break_open: bool) -> Grid:
    w, h = grid.width, grid.height
    wall = [[grid[x, y] == WALL for x in range(w)] for y in range(h)]

    def walls_within(x, y, r):
        n = 0
        for yy in range(y - r, y + r + 1):
            for xx in range(x - r, x + r + 1):
                if not (0 <= xx < w and 0 <= yy < h) or wall[yy][xx]:
                    n += 1
        return n

    out = Grid(w, h, WALL)
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            n1 = walls_within(x, y, 1)
            is_wall = n1 >= 5 or (break_open and walls_within(x, y, 2) <= 2)
            out[x, y] = WALL if is_wall else FLOOR
    return out


def generate(width: int, height: int, rng: random.Random, fill: float = 0.45,
             iterations: int = 5, open_iterations: int = 3) -> Grid:
    grid = Grid(width, height, WALL)
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            grid[x, y] = WALL if rng.random() < fill else FLOOR
    for i in range(iterations):
        grid = step(grid, i < open_iterations)
    return grid
