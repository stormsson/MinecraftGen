"""Classic corridors + rooms. Port of DCSS dgn_build_basic_level (crawl-ref/source/dgn-layouts.cc). GPL v2+.

Includes diamond rooms, lava/water big rooms and _builder_extras (lakes, rivers, pools). Stair glyphs are placed by our pipeline; trail end points are only used
for join_the_dots, as in DCSS."""
from __future__ import annotations

import random

from ..carve import fill_rect, join_the_dots
from ..grid import N4, Grid
from ..extras import builder_extras, diamond_rooms
from ..legend import DEEP, DOOR, FLOOR, LAVA, PASSABLE, SHALLOW, WALL
from ..rand import (choose_weighted, coinflip, one_chance_in, random2, random2avg,
                    x_chance_in_y)

MIN_AREA_PCT = 10.0  # minimum_map_area.ROOMS


def _solid(grid: Grid, x: int, y: int) -> bool:
    return grid[x, y] not in PASSABLE or grid[x, y] == DOOR


def _trail_random_dir(rng, pos: int, bound: int, margin: int) -> int:
    d = 0
    if pos < margin:
        d = 1
    elif pos > bound - margin:
        d = -1
    if d == 0 or x_chance_in_y(rng, 2, 5):
        d = rng.choice((-1, 1))
    return d


def _viable_start(grid: Grid, x: int, y: int) -> bool:
    if grid[x, y] not in (WALL, FLOOR):
        return False
    return any(grid[n] == WALL for n in grid.neighbors(x, y, N4))


def make_trail(grid: Grid, rng, xs, xr, ys, yr, corrlength, intersect_chance, no_corr):
    """Random walk of straight segments. Returns (begin, end) or None."""
    xb2, yb2 = grid.width - 1, grid.height - 1  # X_BOUND_2, Y_BOUND_2 (X_BOUND_1 = 0)
    tries = 200
    while True:
        x, y = xs + random2(rng, xr), ys + random2(rng, yr)
        if _viable_start(grid, x, y):
            break
        tries -= 1
        if tries < 0:
            return None
    begin = (x, y)
    tries, finish, length = 200, 0, 0
    while finish < no_corr:
        if tries == 0:
            return None
        tries -= 1
        dx = dy = 0
        if coinflip(rng):
            dx = _trail_random_dir(rng, x, grid.width, 15)
        else:
            dy = _trail_random_dir(rng, y, grid.height, 15)
        if dx == 0 and dy == 0:
            continue
        if dx == 0 or length == 0:
            length = random2(rng, corrlength) + 2
        for _ in range(length):
            if x < 4:
                dx, dy = 1, 0
            if x > xb2 - 4:
                dx, dy = -1, 0
            if y < 4:
                dx, dy = 0, 1
            if y > yb2 - 4:
                dx, dy = 0, -1
            if grid[x + 2 * dx, y + 2 * dy] == FLOOR and not one_chance_in(rng, intersect_chance):
                break
            x, y = x + dx, y + dy
            if grid[x, y] == WALL:
                grid[x, y] = FLOOR
        if finish == no_corr - 1 and grid[x, y] != FLOOR:
            finish -= 2
        finish += 1
    return begin, (x, y)


def octa_room(grid: Grid, x1: int, y1: int, w: int, h: int, oblique_max: int, kind: str = FLOOR) -> None:
    """Octagon: rectangle with cut corners (DCSS _octa_room). Rock becomes `kind`; existing
    floor stays floor (turns shallow for shallow rooms); doors open up unless kind is wall."""
    oblique = oblique_max
    for x in range(x1, x1 + w):
        for y in range(y1 + oblique, y1 + h - oblique):
            if grid[x, y] == WALL:
                grid[x, y] = kind
            elif grid[x, y] == FLOOR and kind == SHALLOW:
                grid[x, y] = SHALLOW
            elif grid[x, y] == DOOR and kind != WALL:
                grid[x, y] = FLOOR
        if x > x1 + w - oblique_max:
            oblique += 2
        if oblique > 0:
            oblique -= 1


def _box_room_door_spot(grid: Grid, x: int, y: int) -> int:
    w = lambda a, b: grid[a, b] == WALL  # noqa: E731
    if ((grid[x - 1, y] == DOOR and w(x - 1, y - 1) and w(x - 1, y + 1))
            or (grid[x + 1, y] == DOOR and w(x + 1, y - 1) and w(x + 1, y + 1))
            or (grid[x, y - 1] == DOOR and w(x - 1, y - 1) and w(x + 1, y - 1))
            or (grid[x, y + 1] == DOOR and w(x - 1, y + 1) and w(x + 1, y + 1))):
        grid[x, y] = DOOR
        return 2
    n, s, e, o = w(x, y - 1), w(x, y + 1), w(x - 1, y), w(x + 1, y)
    return 1 if (n == s and e == o and n != e) else 0


def box_room(grid: Grid, rng, x1: int, x2: int, y1: int, y2: int) -> None:
    """Wall box drawn over floor, with doors (DCSS _box_room)."""
    for x in range(x1, x2 + 1):
        for y in (y1, y2):
            if grid[x, y] == FLOOR:
                grid[x, y] = WALL
    for y in range(y1 + 1, y2):
        for x in (x1, x2):
            if grid[x, y] == FLOOR:
                grid[x, y] = WALL
    spots = [(x, y) for x in range(x1 + 1, x2) for y in (y1, y2)]
    spots += [(x, y) for y in range(y1 + 1, y2) for x in (x1, x2)]
    states = [_box_room_door_spot(grid, x, y) for x, y in spots]
    forced = states.count(2)
    new = choose_weighted(rng, [(54, 2), (23, 1), (23, 3)])
    if (x2 - x1) * (y2 - y1) < 36 and new > 1:
        new -= 1
    good = [s for s, st in zip(spots, states) if st == 1]
    rng.shuffle(good)
    for s in good[:max(0, new - forced)]:
        grid[s] = DOOR


def big_room(grid: Grid, rng, depth: int = 10) -> None:
    def region():
        return 8 + random2(rng, 30), 8 + random2(rng, 22), 21 + random2(rng, 10), 21 + random2(rng, 8)

    def liquid():
        return DEEP if x_chance_in_y(rng, 14, depth) else LAVA

    kind = FLOOR
    if one_chance_in(rng, 4):
        x, y, w, h = region()
        oblique = 5 + random2(rng, 20)
        if not one_chance_in(rng, 5) or depth < 8 + random2(rng, 8):
            octa_room(grid, x, y, w, h, oblique)
            return
        octa_room(grid, x, y, w, h, oblique, liquid() if depth > 7 else LAVA)
    x, y, w, h = region()
    if depth > 7 and one_chance_in(rng, 4):
        kind = liquid()
    x2, y2 = x + w - 1, y + h - 1
    for yy in range(y, y2 + 1):
        for xx in range(x, x2 + 1):
            if grid[xx, yy] in (WALL, DOOR):
                grid[xx, yy] = kind
    if kind != FLOOR:
        return
    if one_chance_in(rng, 4):  # chequerboard of pillars
        for yy in range(y, y2 + 1):
            for xx in range(x, x2 + 1):
                if grid[xx, yy] == FLOOR and (xx + yy) % 2:
                    grid[xx, yy] = WALL
    elif one_chance_in(rng, 6):  # nested boxes
        i, j, k, l = x, y, x2, y2
        while True:
            i += 2 + random2(rng, 3)
            j += 2 + random2(rng, 3)
            k -= 2 + random2(rng, 3)
            l -= 2 + random2(rng, 3)
            if i >= k - 3 or j >= l - 3:
                break
            box_room(grid, rng, i, k, j, l)


def _good_door_spot(grid: Grid, x: int, y: int) -> bool:
    return grid[x, y] in PASSABLE


def make_room(grid: Grid, rng, sx, sy, ex, ey, max_doors, doorlevel) -> bool:
    find = sum(_good_door_spot(grid, x, sy) + _good_door_spot(grid, x, ey) for x in range(sx, ex + 1))
    find += sum(_good_door_spot(grid, sx, y) + _good_door_spot(grid, ex, y) for y in range(sy + 1, ey))
    diag = sum(_good_door_spot(grid, x, y) for x, y in ((sx, sy), (ex, sy), (sx, ey), (ex, ey)))
    if diag + find > 1 and max_doors == 1:
        return False
    if find == 0 or find > max_doors:
        return False
    fill_rect(grid, sx, sy, ex, ey, FLOOR)

    def maybe_door(x, y, a, b):
        if grid[x, y] == FLOOR and _solid(grid, *a) and _solid(grid, *b) and x_chance_in_y(rng, doorlevel, 10):
            grid[x, y] = DOOR

    for y in range(sy + 1, ey):
        maybe_door(sx - 1, y, (sx - 1, y - 1), (sx - 1, y + 1))
        maybe_door(ex + 1, y, (ex + 1, y - 1), (ex + 1, y + 1))
    for x in range(sx + 1, ex):
        maybe_door(x, sy - 1, (x - 1, sy - 1), (x + 1, sy - 1))
        maybe_door(x, ey + 1, (x - 1, ey + 1), (x + 1, ey + 1))
    return True


def make_random_rooms(grid: Grid, rng, num, max_doors, doorlevel, max_x, max_y, max_room_size):
    i, time_run = 0, 0
    while i < num:
        sx, sy = 8 + random2(rng, max_x), 8 + random2(rng, max_y)
        ex, ey = sx + 2 + random2(rng, max_room_size), sy + 2 + random2(rng, max_room_size)
        if ex >= grid.width - 2 or ey >= grid.height - 2:
            time_run += 1
        elif not make_room(grid, rng, sx, sy, ex, ey, max_doors, doorlevel):
            time_run += 1
        else:
            i += 1
        if time_run > 30:
            time_run = 0
            i += 1


def generate(width: int, height: int, rng: random.Random, depth: int = 10, extras: bool = True) -> Grid:
    if width < 72 or height < 64:
        raise ValueError("basic needs at least 72x64")
    grid = Grid(width, height, WALL)
    corrlength = 2 + random2(rng, 14)
    no_corr = 500 + random2(rng, 500) if one_chance_in(rng, 100) else 30 + random2(rng, 200)
    intersect_chance = 400 if one_chance_in(rng, 20) else random2(rng, 20)

    starts = []
    for xs, xr, ys, yr in ((35, 30, 35, 20), (10, 15, 10, 15), (50, 20, 10, 15)):
        t = make_trail(grid, rng, xs, xr, ys, yr, corrlength, intersect_chance, no_corr)
        if t:
            starts.append(t[0])
    for i, a in enumerate(starts):
        for b in starts[i + 1:]:
            join_the_dots(grid, rng, a, b)

    if depth > 1 and one_chance_in(rng, 16):
        big_room(grid, rng, depth)
    if random2(rng, depth) > 6 and one_chance_in(rng, 3):
        diamond_rooms(grid, rng, depth, octa_room)

    doorlevel = random2(rng, 11)
    roomsize = 4 + random2(rng, 5)
    roomsize += random2(rng, 6)
    no_rooms = choose_weighted(rng, [(636, 5 + random2avg(rng, 29, 2)), (49, 100), (15, 1)])
    make_random_rooms(grid, rng, no_rooms, 2 + random2(rng, 8), doorlevel, 50, 40, roomsize)
    make_random_rooms(grid, rng, 1 + random2(rng, 3), 1, doorlevel, 55, 45, 6)
    if extras:
        builder_extras(grid, rng, depth)
    return grid
