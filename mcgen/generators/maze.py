"""Maze. Backtracker from DCSS dig_maze (layout_roguey), plus the ideas of layout_grid_maze
(cut extra walls to make a less tree-like layout, doors sometimes) and optional rooms
("rooms and mazes"). GPL v2+.

Lattice: passages on odd coordinates, walls on even ones. Width 1 per cell; the reader scales."""
from __future__ import annotations

import random

from .. import post
from ..carve import backtrack_maze, fill_rect
from ..grid import Grid
from ..legend import DOOR, FLOOR, WALL
from ..rand import coinflip, one_chance_in, random_range, x_chance_in_y

MIN_AREA_PCT = 7.5  # minimum_map_area.CORRIDORS


def _odd(rng, low: int, high: int) -> int:
    """Random odd number in [low, high]."""
    low += 1 - low % 2
    high -= 1 - high % 2
    return low + 2 * rng.randint(0, (high - low) // 2)


def place_rooms(grid: Grid, rng, count: int, size_min: int, size_max: int,
                tries: int = 200) -> list[tuple[int, int, int, int]]:
    rooms = []
    xmax, ymax = grid.width - 2, grid.height - 2
    while len(rooms) < count and tries > 0:
        tries -= 1
        w, h = _odd(rng, size_min, size_max), _odd(rng, size_min, size_max)
        if w + 2 > xmax or h + 2 > ymax:
            continue
        x1, y1 = _odd(rng, 1, xmax - w), _odd(rng, 1, ymax - h)
        x2, y2 = x1 + w - 1, y1 + h - 1
        if x2 > xmax - 1 or y2 > ymax - 1:
            continue
        if all(grid[x, y] == WALL for y in range(y1 - 1, y2 + 2) for x in range(x1 - 1, x2 + 2)):
            fill_rect(grid, x1, y1, x2, y2, FLOOR)
            rooms.append((x1, y1, x2, y2))
    return rooms


def _connectors(grid: Grid, zone_of: dict) -> list[tuple[tuple[int, int], int, int]]:
    """Wall cells between two passable cells (opposite sides) of different zones."""
    out = []
    for x in range(1, grid.width - 1):
        for y in range(1, grid.height - 1):
            if grid[x, y] != WALL:
                continue
            for a, b in (((x - 1, y), (x + 1, y)), ((x, y - 1), (x, y + 1))):
                za, zb = zone_of.get(a), zone_of.get(b)
                if za is not None and zb is not None and za != zb:
                    out.append(((x, y), za, zb))
    return out


def braid(grid: Grid, rng, fraction: float, room_cells: set) -> int:
    """Remove a fraction of dead ends by opening one wall toward another passage."""
    opened = 0
    dead_ends = [(x, y) for x in range(1, grid.width - 1, 2) for y in range(1, grid.height - 1, 2)
                 if grid[x, y] == FLOOR and (x, y) not in room_cells
                 and sum(grid.passable(*n) for n in grid.neighbors(x, y)) == 1]
    rng.shuffle(dead_ends)
    for x, y in dead_ends[:round(len(dead_ends) * fraction)]:
        if sum(grid.passable(*n) for n in grid.neighbors(x, y)) != 1:
            continue  # already fixed by a previous opening
        options = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                   if 0 < x + 2 * dx < grid.width - 1 and 0 < y + 2 * dy < grid.height - 1
                   and grid[x + dx, y + dy] == WALL and grid.passable(x + 2 * dx, y + 2 * dy)]
        if options:
            grid[rng.choice(options)] = FLOOR
            opened += 1
    return opened


def generate(width: int, height: int, rng: random.Random, rooms: int | None = None,
             room_min: int = 3, room_max: int = 9, braid_fraction: float | None = None,
             loops: float = 0.02, doors: bool | None = None) -> Grid:
    grid = Grid(width, height, WALL)
    if rooms is None:
        rooms = 0 if coinflip(rng) else random_range(rng, 4, 10)
    if braid_fraction is None:  # layout_grid_maze: detree 9 times in 10
        braid_fraction = rng.uniform(0.2, 0.6) if x_chance_in_y(rng, 9, 10) else 0.0
    if doors is None:
        doors = x_chance_in_y(rng, 2, 3)

    room_list = place_rooms(grid, rng, rooms, room_min, room_max)
    room_cells = {(x, y) for x1, y1, x2, y2 in room_list
                  for y in range(y1, y2 + 1) for x in range(x1, x2 + 1)}

    # Fill all remaining space with maze regions.
    xmax, ymax = width - 2 - (width % 2 == 0), height - 2 - (height % 2 == 0)
    for y in range(1, ymax + 1, 2):
        for x in range(1, xmax + 1, 2):
            if grid[x, y] == WALL:
                backtrack_maze(grid, rng, 1, 1, xmax, ymax, (x, y))

    # Join regions: spanning tree over zones (union-find), plus a few extra openings (loops).
    zone_of = {c: i for i, z in enumerate(post.zones(grid)) for c in z}
    parent = list(range(max(zone_of.values(), default=-1) + 1))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    connectors = _connectors(grid, zone_of)
    rng.shuffle(connectors)
    for (x, y), za, zb in connectors:
        ra, rb = find(za), find(zb)
        if ra != rb:
            parent[ra] = rb
        elif not x_chance_in_y(rng, round(loops * 1000), 1000):
            continue
        near_room = any(n in room_cells for n in grid.neighbors(x, y))
        grid[x, y] = DOOR if near_room and doors and not one_chance_in(rng, 3) else FLOOR

    if braid_fraction > 0:
        braid(grid, rng, braid_fraction, room_cells)
    return grid
