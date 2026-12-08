"""Shared carving primitives (DCSS l-dgnbld.cc / dungeon.cc)."""
from __future__ import annotations

import random

from .grid import Grid
from .legend import DOOR, FLOOR, PASSABLE, WALL
from .rand import random2, x_chance_in_y


def fill_rect(grid: Grid, x1: int, y1: int, x2: int, y2: int, glyph: str) -> None:
    for y in range(y1, y2 + 1):
        for x in range(x1, x2 + 1):
            grid[x, y] = glyph


def make_box(grid: Grid, x1: int, y1: int, x2: int, y2: int, wall: str = WALL) -> None:
    """Box outline (inclusive)."""
    for x in range(x1, x2 + 1):
        grid[x, y1] = grid[x, y2] = wall
    for y in range(y1, y2 + 1):
        grid[x1, y] = grid[x2, y] = wall


def make_box_doors(grid: Grid, rng: random.Random, x1: int, y1: int, x2: int, y2: int,
                   number: int = 1, door: str = DOOR) -> int:
    """DCSS make_box_doors (thickness 1): doors on the box outline, not on corners,
    only where both the outside and inside cells are passable."""
    size_x, size_y = x2 - x1 - 1, y2 - y1 - 1
    positions = 2 * size_x + 2 * size_y
    if positions <= 0:
        return 0
    placed, sanity = 0, 0
    while placed < number and sanity < number * 100:
        sanity += 1
        p = random2(rng, positions)
        if p < size_x:
            x, y, out, inn = x1 + 1 + p, y1, (0, -1), (0, 1)
        elif p < 2 * size_x:
            x, y, out, inn = x1 + 1 + p - size_x, y2, (0, 1), (0, -1)
        elif p < 2 * size_x + size_y:
            x, y, out, inn = x1, y1 + 1 + p - 2 * size_x, (-1, 0), (1, 0)
        else:
            x, y, out, inn = x2, y1 + 1 + p - 2 * size_x - size_y, (1, 0), (-1, 0)
        ox, oy, ix, iy = x + out[0], y + out[1], x + inn[0], y + inn[1]
        if (grid.in_bounds(ox, oy) and grid[ox, oy] in PASSABLE and grid[ix, iy] in PASSABLE):
            grid[x, y] = door
            placed += 1
    return placed


def _sign(v: int) -> int:
    return (v > 0) - (v < 0)


def dig_path(grid: Grid, rng: random.Random, a: tuple[int, int], b: tuple[int, int],
             glyph: str = FLOOR, overwrite: str = WALL) -> None:
    """Orthogonal random walk from a to b, biased by remaining distance (roguey link_rooms).
    Also used as a simplified join_the_dots."""
    x, y = a
    if grid[x, y] in overwrite:
        grid[x, y] = glyph
    while (x, y) != b:
        dx, dy = b[0] - x, b[1] - y
        if dx and x_chance_in_y(rng, abs(dx), abs(dx) + abs(dy)):
            x += _sign(dx)
        else:
            y += _sign(dy)
        if grid[x, y] in overwrite:
            grid[x, y] = glyph


join_the_dots = dig_path


def backtrack_maze(grid: Grid, rng: random.Random, x1: int, y1: int, x2: int, y2: int,
                   start: tuple[int, int], glyph: str = FLOOR) -> list[tuple[int, int]]:
    """Recursive backtracker on the lattice {x1 + 2i, y1 + 2j} inside the box (iterative version
    of DCSS dig_maze in layout_roguey). Only carves into cells that are not already `glyph`.
    Returns the carved lattice cells in visit order."""
    sx, sy = start
    grid[sx, sy] = glyph
    visited = [start]
    stack = [start]
    while stack:
        x, y = stack[-1]
        options = [(x + dx, y + dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
                   if x1 <= x + dx <= x2 and y1 <= y + dy <= y2 and grid[x + dx, y + dy] != glyph]
        if not options:
            stack.pop()
            continue
        nx, ny = rng.choice(options)
        grid[(x + nx) // 2, (y + ny) // 2] = glyph
        grid[nx, ny] = glyph
        stack.append((nx, ny))
        visited.append((nx, ny))
    return visited
