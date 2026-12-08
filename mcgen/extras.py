"""Water and lava extras. Ports from DCSS (GPL v2+):
dgn-layouts.cc: _place_pool, _many_pools, _build_river, _build_lake, _builder_extras, _diamond_rooms
l-dgnbld.cc: add_pools, widen_paths, remove_isolated_glyphs"""
from __future__ import annotations

import random

from .grid import N4, N8, Grid
from .legend import DEEP, FLOOR, LAVA, PASSABLE, SHALLOW, WALL
from .rand import choose_weighted, coinflip, one_chance_in, random2, random2avg, random_range, x_chance_in_y


def _roll_dice(rng, n, sides):
    return sum(1 + random2(rng, sides) for _ in range(n))


def place_pool(grid: Grid, rng: random.Random, kind: str, x1: int, y1: int, x2: int, y2: int) -> None:
    """Rounded pool inside the box, only over floor."""
    if x1 >= x2 - 4 or y1 >= y2 - 4:
        return
    left = x1 + 2 + random2(rng, x2 - x1)
    right = x2 - 2 - random2(rng, x2 - x1)
    half = (y2 - y1) // 2
    for j in range(y1 + 1, y2 - 1):
        for i in range(x1 + 1, x2 - 1):
            if left <= i <= right and grid[i, j] == FLOOR:
                grid[i, j] = kind
        if j - y1 < half or one_chance_in(rng, 4):
            if left > x1 + 1:
                left -= random2(rng, 3)
            if right < x2 - 1:
                right += random2(rng, 3)
        if left < x2 - 1 and (j - y1 >= half or left <= x1 + 2 or one_chance_in(rng, 4)):
            left += random2(rng, 3)
        if right > x1 + 1 and (j - y1 >= half or right >= x2 - 2 or one_chance_in(rng, 4)):
            right -= random2(rng, 3)


def many_pools(grid: Grid, rng: random.Random, kind: str) -> int:
    """20-28 pools placed in areas that are entirely floor."""
    num, pools = 20 + random2avg(rng, 9, 2), 0
    xb2, yb2 = grid.width - 1, grid.height - 1
    for _ in range(30000):
        if pools >= num:
            break
        i, j = random_range(rng, 1, xb2 - 21), random_range(rng, 1, yb2 - 21)
        k, l = i + 2 + _roll_dice(rng, 2, 9), j + 2 + _roll_dice(rng, 2, 9)
        if all(grid[x, y] == FLOOR for y in range(j, l) for x in range(i, k)):
            place_pool(grid, rng, kind, i, j, k, l)
            pools += 1
    return pools


def build_river(grid: Grid, rng: random.Random, kind: str) -> None:
    """A river crossing the map west to east, 2-6 wide. Cuts through rock too."""
    w, h = grid.width, grid.height
    width = 3 + random2(rng, 4)
    y = 10 - width + random2avg(rng, h - 10, 3)
    for i in range(5, w - 5):
        if one_chance_in(rng, 3):
            y += 1
        if one_chance_in(rng, 3):
            y -= 1
        if coinflip(rng):
            width += 1
        if coinflip(rng):
            width -= 1
        width = max(2, min(6, width))
        for j in range(y, y + width):
            if 5 <= j <= h - 5 and not one_chance_in(rng, 200):
                grid[i, j] = SHALLOW if width == 2 and kind == DEEP and coinflip(rng) else kind


def build_lake(grid: Grid, rng: random.Random, kind: str) -> None:
    w, h = grid.width, grid.height
    x1, y1 = 5 + random2(rng, w - 30), 5 + random2(rng, h - 30)
    x2, y2 = x1 + 4 + random2(rng, 16), y1 + 8 + random2(rng, 12)
    for j in range(y1, y2):
        if coinflip(rng):
            x1 += random2(rng, 3)
        if coinflip(rng):
            x1 -= random2(rng, 3)
        if coinflip(rng):
            x2 += random2(rng, 3)
        if coinflip(rng):
            x2 -= random2(rng, 3)
        if j - y1 < (y2 - y1) // 2:
            x2 += random2(rng, 3)
            x1 -= random2(rng, 3)
        else:
            x2 -= random2(rng, 3)
            x1 += random2(rng, 3)
        for i in range(x1, x2):
            if 5 <= j <= h - 5 and 5 <= i <= w - 5 and not one_chance_in(rng, 200):
                grid[i, j] = kind


def builder_extras(grid: Grid, rng: random.Random, depth: int) -> None:
    """DCSS _builder_extras (main Dungeon branch rules)."""
    if depth > 6 and one_chance_in(rng, 10):
        kind = DEEP if (depth < 11 or coinflip(rng)) else LAVA
        if one_chance_in(rng, 15):
            return  # DCSS: pools of trees; trees arrive with step 7
        many_pools(grid, rng, kind)
        return
    river = SHALLOW if one_chance_in(rng, 5 + depth) else DEEP
    if depth > 11 and (one_chance_in(rng, 5) or (depth > 15 and not one_chance_in(rng, 5))):
        river = LAVA
    if depth > 8 and one_chance_in(rng, 16):
        build_river(grid, rng, river)
    elif depth > 8 and one_chance_in(rng, 12):
        build_lake(grid, rng, river if river != SHALLOW else DEEP)


def diamond_rooms(grid: Grid, rng: random.Random, depth: int, octa_room) -> None:
    """DCSS _diamond_rooms: 1-10 diamond-shaped rooms, often filled with liquid."""
    kind = DEEP
    if depth > 5 + random2(rng, 5) and coinflip(rng):
        kind = SHALLOW
    if depth > 10 + random2(rng, 5) and coinflip(rng):
        kind = DEEP
    if depth > 17 and coinflip(rng):
        kind = LAVA
    if depth > 10 and one_chance_in(rng, 15):
        kind = WALL
    for _ in range(1 + random2(rng, 10)):
        left, top = 8 + random2(rng, 43), 8 + random2(rng, 35)
        w, h = 6 + random2(rng, 15), 6 + random2(rng, 10)
        if left + w >= grid.width - 1 or top + h >= grid.height - 1:
            continue
        octa_room(grid, left, top, w, h, w // 2, kind)


def add_pools(grid: Grid, rng: random.Random, contents: dict[str, int], pool_size: int = 100,
              seed_separation: int = 2, replace: str = FLOOR, border: str = FLOOR) -> None:
    """Grow pool seeds over `replace` cells until they meet; paths (border) stay between pools.
    Each pool gets a glyph from `contents` ({glyph: weight})."""
    NO_POOL, IN_LIST, BORDER, FORBIDDEN = -1, -2, -3, -4
    w, h = grid.width, grid.height
    idx = [[NO_POOL if grid[x, y] in replace else FORBIDDEN for x in range(w)] for y in range(h)]
    floors = [(x, y) for y in range(h) for x in range(w) if idx[y][x] == NO_POOL]
    goal = (len(floors) + random2(rng, pool_size)) // max(1, pool_size)
    seeds: list[tuple[int, int]] = []
    sep2 = seed_separation * seed_separation
    for _ in range(goal):
        if not floors:
            break
        i = random2(rng, len(floors))
        c = floors[i]
        floors[i] = floors[-1]
        floors.pop()
        if all((c[0] - s[0]) ** 2 + (c[1] - s[1]) ** 2 >= sep2 for s in seeds):
            seeds.append(c)
    open_list = []
    for p, (x, y) in enumerate(seeds):
        idx[y][x] = p
        for nx, ny in grid.neighbors(x, y, N4):
            if idx[ny][nx] == NO_POOL:
                idx[ny][nx] = IN_LIST
                open_list.append((nx, ny))
    while open_list:
        i = random2(rng, len(open_list))
        x, y = open_list[i]
        open_list[i] = open_list[-1]
        open_list.pop()
        chosen = NO_POOL
        for nx, ny in grid.neighbors(x, y, N8):
            v = idx[ny][nx]
            if v >= 0:
                if chosen == NO_POOL:
                    chosen = v
                elif chosen != v:
                    chosen = BORDER
                    break
            elif v == FORBIDDEN:
                chosen = BORDER
                break
        if chosen != NO_POOL:
            idx[y][x] = chosen
            for nx, ny in grid.neighbors(x, y, N4):
                if idx[ny][nx] == NO_POOL:
                    idx[ny][nx] = IN_LIST
                    open_list.append((nx, ny))
        else:
            idx[y][x] = NO_POOL
    bag = [(wt, g) for g, wt in contents.items() if wt > 0]
    glyphs = [choose_weighted(rng, bag) for _ in seeds]
    for y in range(h):
        for x in range(w):
            v = idx[y][x]
            if v >= 0:
                grid[x, y] = glyphs[v]
            elif v in (NO_POOL, BORDER, IN_LIST):
                grid[x, y] = border


def _neighbour_cells(grid: Grid, x: int, y: int, boxy: bool):
    return grid.neighbors(x, y, N8 if boxy else N4)


def widen_paths(grid: Grid, rng: random.Random, find: str, percent: int, replace: str = FLOOR,
                passable: set = PASSABLE, boxy: bool = False) -> None:
    """Turn `find` cells into `replace`, more likely the more passable neighbours they have."""
    if percent == 30:
        table = [0, 30, 52, 66, 76, 84, 89, 92, 95]
    elif percent == 50:
        table = [0, 50, 75, 88, 94, 97, 99, 100, 100]
    else:
        anti = 10 - percent // 10
        cur, div, table = 10 * anti, 1, [0]
        for _ in range(8):
            table.append(100 - cur // div)
            cur *= anti
            div *= 10
    todo = []
    for y in range(1, grid.height - 1):
        for x in range(1, grid.width - 1):
            if grid[x, y] in find:
                n = sum(1 for c in _neighbour_cells(grid, x, y, boxy) if grid[c] in passable)
                if x_chance_in_y(rng, table[n], 100):
                    todo.append((x, y))
    for c in todo:
        grid[c] = replace


def remove_isolated_glyphs(grid: Grid, rng: random.Random, find: str, percent: int = 100,
                           replace: str = FLOOR, boxy: bool = False) -> None:
    for y in range(1, grid.height - 1):
        for x in range(1, grid.width - 1):
            if grid[x, y] in find and x_chance_in_y(rng, percent, 100):
                if not any(grid[c] in find for c in _neighbour_cells(grid, x, y, boxy)):
                    grid[x, y] = replace
