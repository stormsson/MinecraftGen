"""Rogue-style grid of rooms. Port of DCSS layout_roguey (dat/des/builder/layout.des). GPL v2+.

Skipped from DCSS: the 'special_room' subvault, vault masks, stair glyphs (our pipeline places stairs)."""
from __future__ import annotations

import random
from dataclasses import dataclass

from ..carve import backtrack_maze, dig_path, fill_rect, make_box, make_box_doors
from ..grid import Grid
from ..legend import DOOR, FLOOR, WALL
from ..rand import choose_weighted, one_chance_in, random2, random_range, x_chance_in_y

MIN_AREA_PCT = 10.0  # minimum_map_area.ROOMS


@dataclass
class Room:
    x1: int
    y1: int
    x2: int
    y2: int
    present: bool
    maze: bool
    door: str


def dig_maze(grid: Grid, rng: random.Random, room: Room) -> None:
    """DCSS dig_maze: backtracker from a random lattice point of the room."""
    sx = 2 * random2(rng, (room.x2 - room.x1) // 2) + room.x1
    sy = 2 * random2(rng, (room.y2 - room.y1) // 2) + room.y1
    backtrack_maze(grid, rng, room.x1, room.y1, room.x2, room.y2, (sx, sy))


def _pick(rng, low, high, ok, tries=200):
    v = random_range(rng, low, high)
    while not ok(v) and tries > 0:
        v = random_range(rng, low, high)
        tries -= 1
    return v


def link_rooms(grid: Grid, rng: random.Random, r1: Room, r2: Room, sideways: bool) -> None:
    if sideways:
        y1 = _pick(rng, r1.y1 + 1, r1.y2 - 1, lambda v: not r1.maze or grid[r1.x2, v] == FLOOR)
        y2 = _pick(rng, r2.y1 + 1, r2.y2 - 1,
                   lambda v: (not r2.maze or grid[r2.x1, v] == FLOOR) and (v != y1 or one_chance_in(rng, 3)))
        x1, x2 = r1.x2 + 1, r2.x1 - 1
        if x2 - x1 >= 2:
            grid[x1, y1], grid[x2, y2] = r1.door, r2.door
            x1, x2 = x1 + 1, x2 - 1
    else:
        x1 = _pick(rng, r1.x1 + 1, r1.x2 - 1, lambda v: not r1.maze or grid[v, r1.y2] == FLOOR)
        x2 = _pick(rng, r2.x1 + 1, r2.x2 - 1,
                   lambda v: (not r2.maze or grid[v, r2.y1] == FLOOR) and (v != x1 or one_chance_in(rng, 3)))
        y1, y2 = r1.y2 + 1, r2.y1 - 1
        if y2 - y1 >= 2:
            grid[x1, y1], grid[x2, y2] = r1.door, r2.door
            y1, y2 = y1 + 1, y2 - 1
    dig_path(grid, rng, (x1, y1), (x2, y2))


def generate(width: int, height: int, rng: random.Random, rows: int | None = None,
             cols: int | None = None, depth: int = 10) -> Grid:
    grid = Grid(width, height, WALL)
    if rows is None:
        rows = choose_weighted(rng, [(10, 5), (5, 4), (1, 3)])
    if cols is None:
        cols = choose_weighted(rng, [(10, 5), (5, 4), (1, 3)])
    xspace, yspace = 13 + 2 * (5 - cols), 11 + 2 * (5 - rows)
    xsize, ysize = 6 + 2 * (5 - cols), 6 + 2 * (5 - rows)
    need_w = (cols - 1) * xspace + 8 + xsize + 4 + 2 + 2
    need_h = (rows - 1) * yspace + 8 + ysize + 2 + 2 + 2
    if width < need_w or height < need_h:
        raise ValueError(f"roguey {cols}x{rows} needs at least {need_w}x{need_h}")

    rooms: list[Room] = []
    for gy in range(rows):
        for gx in range(cols):
            bx, by = gx * xspace + 8, gy * yspace + 8
            room = Room(
                x1=bx + random2(rng, 4), y1=by + random2(rng, 4),
                x2=bx + xsize + random2(rng, 5), y2=by + ysize + random2(rng, 3),
                present=not one_chance_in(rng, 6),  # Rogue: ~1 room in 6 missing
                maze=random2(rng, 10) < depth - 1 and one_chance_in(rng, 15),
                door=FLOOR if one_chance_in(rng, 3) else DOOR,
            )
            if room.maze:
                room.x2 += (room.x2 - room.x1) % 2
                room.y2 += (room.y2 - room.y1) % 2
            rooms.append(room)

    for r in rooms:
        if not r.present:
            continue
        if r.maze:
            dig_maze(grid, rng, r)
        else:
            fill_rect(grid, r.x1, r.y1, r.x2, r.y2, FLOOR)
            if (r.x2 - r.x1 > 5 and r.y2 - r.y1 > 5 and x_chance_in_y(rng, depth - 9, 450)):
                make_box(grid, r.x1 + 1, r.y1 + 1, r.x2 - 1, r.y2 - 1)
                make_box_doors(grid, rng, r.x1 + 1, r.y1 + 1, r.x2 - 1, r.y2 - 1)

    for i, r in enumerate(rooms):
        if not r.present:
            continue
        col = i % cols
        # nearest present room to the right in the same row
        for j in range(i + 1, i + (cols - col)):
            if rooms[j].present:
                link_rooms(grid, rng, r, rooms[j], True)
                break
        # nearest present room below in the same column
        for j in range(i + cols, len(rooms), cols):
            if rooms[j].present:
                link_rooms(grid, rng, r, rooms[j], False)
                break
    return grid
