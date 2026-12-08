"""Cities. GPL v2+.

chaotic_city: port of DCSS dgn_build_chaotic_city_level (crawl-ref/source/dgn-layouts.cc).
  Boxes on an open square: solid blocks or hollow houses with doors, plus an optional market square.
stronghold: port of DCSS layout_stronghold (dat/des/builder/layout_city.des) on omnigrid BSP.
  Clusters of joined cells become buildings with internal passages and doors; the rest is open ground.
  Param `walls` adds a fortress curtain wall with corner towers and gates (not in DCSS).

Street floor is OUTDOOR (`,`, open sky); building interiors are FLOOR (`.`)."""
from __future__ import annotations

import random

from .. import omnigrid
from ..carve import connect_adjacent_rooms, fill_rect
from ..grid import Grid
from ..legend import DOOR, FLOOR, OUTDOOR, WALL
from ..rand import choose_weighted, coinflip, one_chance_in, random2, random_range, x_chance_in_y
from .basic import box_room, octa_room

MIN_AREA_PCT = 20.0  # minimum_map_area.CITY


def _to_outdoor(grid: Grid, indoor: set) -> None:
    for x, y in grid.coords():
        if grid[x, y] == FLOOR and (x, y) not in indoor:
            grid[x, y] = OUTDOOR


def chaotic_city(width: int, height: int, rng: random.Random, boxes: int | None = None,
                 market: bool | None = None) -> Grid:
    if width < 60 or height < 50:
        raise ValueError("chaotic_city needs at least 60x50")
    grid = Grid(width, height, WALL)
    if boxes is None:
        boxes = choose_weighted(rng, [(32, 4000), (24, 3000), (16, 5000), (8, 2000), (1, 1000)])
    fill_rect(grid, 10, 10, width - 10, height - 10, FLOOR)
    indoor: set = set()
    for _ in range(boxes):
        rw = 3 + random2(rng, 7)
        rw += random2(rng, 5)
        rh = 3 + random2(rng, 7)
        rh += random2(rng, 5)
        b1x = 11 + random2(rng, width - 21 - rw)
        b1y = 11 + random2(rng, height - 21 - rh)
        b2x, b2y = b1x + rw, b1y + rh
        # _count_antifeature_in_box(b1x-1, b1y-1, b2x+2, b2y+2): area plus margin must be all floor
        if any(grid[x, y] != FLOOR for y in range(b1y - 1, b2y + 2) for x in range(b1x - 1, b2x + 2)):
            continue
        if one_chance_in(rng, 3):
            box_room(grid, rng, b1x, b2x, b1y, b2y)
            indoor |= {(x, y) for y in range(b1y + 1, b2y) for x in range(b1x + 1, b2x)}
        else:
            fill_rect(grid, b1x, b1y, b2x, b2y, WALL)
    if market is None:
        market = one_chance_in(rng, 4)
    if market:  # market square, region (25, 25)-(55, 45) on an 80x70 map
        mx1, my1 = width * 25 // 80, height * 25 // 70
        mx2, my2 = width * 55 // 80, height * 45 // 70
        oblique = 0 if one_chance_in(rng, 4) else 5 + random2(rng, 20)
        octa_room(grid, mx1, my1, mx2 - mx1, my2 - my1, oblique)
        indoor -= {(x, y) for y in range(my1, my2 + 1) for x in range(mx1, mx2 + 1)}
    _to_outdoor(grid, indoor)
    return grid


def _area_within(rng, c, minx, miny, padx, pady):
    w, h = c.x2 - c.x1 + 1 - 2 * padx, c.y2 - c.y1 + 1 - 2 * pady
    if w < minx or h < miny:
        return None
    sx, sy = random_range(rng, minx, w), random_range(rng, miny, h)
    px = random_range(rng, c.x1 + padx, c.x2 - padx - sx + 1)
    py = random_range(rng, c.y1 + pady, c.y2 - pady - sy + 1)
    return px, py, px + sx - 1, py + sy - 1


def stronghold(width: int, height: int, rng: random.Random, walls: bool | None = None,
               min_cell: int | None = None) -> Grid:
    grid = Grid(width, height, WALL)
    if min_cell is None:
        min_cell = random_range(rng, 3, 6)
    multiplier = rng.uniform(0.95, 0.97)
    pad = [random_range(rng, 2, 10) for _ in range(4)]
    bx1, by1, bx2, by2 = 1 + pad[0], 1 + pad[1], width - 2 - pad[2], height - 2 - pad[3]
    cells = omnigrid.subdivide(rng, bx1, by1, bx2, by2, minimum_size=min_cell, initial_chance=100,
                               level_multiplier=multiplier, guaranteed_divides=8)

    def has_edge(group):
        return any(len({b.dir for b in c.borders}) < 4 for c in group)

    def wgroup(group):
        if has_edge(group) or group.would_link:
            return 0
        return 10 * len(group)

    def countborders(cell):
        gs = []
        for b in cell.borders:
            if len(b.with_.group) > 1 and b.with_.group not in gs:
                gs.append(b.with_.group)
        return gs

    def wcell(cell):
        if cell.borders_left == 0:
            return 0
        if len(cell.group) > 1:
            return 10
        gs = countborders(cell)
        if len(gs) > 1:
            cell.group.would_link = True
            return 0
        if len(gs) == 1:
            cell.link_to = gs[0]
        return 10

    def wbord(b):
        if b.style is not None or b.len < 3 or has_edge(b.with_.group):
            return 0
        if b.with_.group is b.of.group:
            return 5
        if len(b.of.group) > 1:
            if b.with_.group.would_link:
                return 0
            if len(countborders(b.of)) > 1:
                b.with_.group.would_link = True
                return 0
            return 10
        if b.of.link_to is None or b.of.link_to is b.with_.group:
            return 10
        return 0

    omnigrid.connect(rng, cells, wgroup, wcell, wbord, style="internal", max_iterations=100)

    indoor: set = set()
    for c in cells:
        internal = [b for b in c.borders if b.style == "internal"]
        if internal:
            fill_rect(grid, c.x1, c.y1, c.x2, c.y2, WALL)
            fill_rect(grid, c.x1 + 1, c.y1 + 1, c.x2 - 1, c.y2 - 1, FLOOR)
            indoor |= {(x, y) for y in range(c.y1, c.y2 + 1) for x in range(c.x1, c.x2 + 1)}
            for b in internal:
                if b.is_wall is None:
                    if one_chance_in(rng, 4):
                        b.is_wall = coinflip(rng)
                        b.inverse.is_wall = not b.is_wall
                    else:
                        b.is_wall = b.inverse.is_wall = False
                if not b.is_wall:
                    if b.dir % 2 == 0:
                        fill_rect(grid, b.x1 + 1, b.y1, b.x2 - 1, b.y2, FLOOR)
                    else:
                        fill_rect(grid, b.x1, b.y1 + 1, b.x2, b.y2 - 1, FLOOR)
        else:
            fill_rect(grid, c.x1, c.y1, c.x2, c.y2, FLOOR)
            if x_chance_in_y(rng, 4, 5):
                area = _area_within(rng, c, 1, 1, 1, 1)
                if area:
                    fill_rect(grid, *area, WALL)

    connect_adjacent_rooms(grid, rng, 100, 400)
    connect_adjacent_rooms(grid, rng, 0, 400, check_distance=3)

    if walls is None:
        walls = coinflip(rng)
    if walls:
        _fortify(grid, rng, bx1, by1, bx2, by2, indoor)
    _to_outdoor(grid, indoor)
    return grid


def _fortify(grid: Grid, rng, x1, y1, x2, y2, indoor: set) -> None:
    """Curtain wall on the city bounds, open ground outside it, a hollow 5x5 tower on each corner
    with a door into the city, and 1-3 gates two cells wide."""
    for y in range(1, grid.height - 1):
        for x in range(1, grid.width - 1):
            if not (x1 <= x <= x2 and y1 <= y <= y2):
                grid[x, y] = FLOOR
    for x in range(x1, x2 + 1):
        grid[x, y1] = grid[x, y2] = WALL
    for y in range(y1, y2 + 1):
        grid[x1, y] = grid[x2, y] = WALL
    for cx, cy in ((x1, y1), (x2, y1), (x1, y2), (x2, y2)):
        fill_rect(grid, cx - 2, cy - 2, cx + 2, cy + 2, WALL)
        fill_rect(grid, cx - 1, cy - 1, cx + 1, cy + 1, FLOOR)
        indoor |= {(x, y) for y in range(cy - 1, cy + 2) for x in range(cx - 1, cx + 2)}
        dx, dy = (1 if cx == x1 else -1), (1 if cy == y1 else -1)
        grid[cx + 2 * dx, cy + dy] = DOOR
        grid[cx + 3 * dx, cy + dy] = FLOOR
    sides = ["n", "s", "w", "e"]
    rng.shuffle(sides)
    for side in sides[:random_range(rng, 1, 3)]:
        if side in "ns":
            gx, gy, step = random_range(rng, x1 + 4, x2 - 5), (y1 if side == "n" else y2), (1 if side == "n" else -1)
            for x in (gx, gx + 1):
                grid[x, gy] = grid[x, gy + step] = FLOOR
        else:
            gx, gy, step = (x1 if side == "w" else x2), random_range(rng, y1 + 4, y2 - 5), (1 if side == "w" else -1)
            for y in (gy, gy + 1):
                grid[gx, y] = grid[gx + step, y] = FLOOR


