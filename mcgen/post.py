"""Post-processing shared by all generators (DCSS: zonify.lua, minimum_map_area.lua,
_dgn_verify_connectivity in dungeon.cc)."""
from __future__ import annotations

import random
from collections import deque

from .grid import N8, Grid
from .legend import DOWN, PASSABLE, UP, VOID, WALL


def zones(grid: Grid) -> list[list[tuple[int, int]]]:
    """4-connected zones of passable cells, largest first."""
    seen = [[False] * grid.width for _ in range(grid.height)]
    result = []
    for x, y in grid.coords():
        if seen[y][x] or not grid.passable(x, y):
            continue
        zone = []
        seen[y][x] = True
        queue = deque([(x, y)])
        while queue:
            cx, cy = queue.popleft()
            zone.append((cx, cy))
            for nx, ny in grid.neighbors(cx, cy):
                if not seen[ny][nx] and grid.passable(nx, ny):
                    seen[ny][nx] = True
                    queue.append((nx, ny))
        result.append(zone)
    result.sort(key=len, reverse=True)
    return result


def fill_small_zones(grid: Grid, keep: int = 1, fill: str = WALL) -> int:
    """Keep the `keep` largest zones, fill the rest. Returns cells filled."""
    filled = 0
    for zone in zones(grid)[keep:]:
        for x, y in zone:
            grid[x, y] = fill
        filled += len(zone)
    return filled


def is_connected(grid: Grid) -> bool:
    return len(zones(grid)) == 1


def floor_pct(grid: Grid) -> float:
    return 100.0 * grid.count(PASSABLE) / (grid.width * grid.height)


def bfs_distances(grid: Grid, start: tuple[int, int]) -> dict[tuple[int, int], int]:
    dist = {start: 0}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for n in grid.neighbors(x, y):
            if n not in dist and grid.passable(*n):
                dist[n] = dist[(x, y)] + 1
                queue.append(n)
    return dist


def place_stairs(grid: Grid, rng: random.Random,
                 exclude: set | frozenset = frozenset()) -> tuple[tuple[int, int], tuple[int, int]]:
    """Entrance and exit roughly as far apart as possible (double BFS sweep).
    Never on a marker or on a cell in `exclude` (prefab cells)."""
    from .legend import MARKERS

    def ok(c):
        return c not in exclude and grid[c] not in MARKERS
    floor = [c for c in grid.coords() if grid.passable(*c) and ok(c)]
    if len(floor) < 2:
        raise ValueError("not enough floor for stairs")
    d0 = {c: d for c, d in bfs_distances(grid, rng.choice(floor)).items() if ok(c)}
    a = max(d0, key=d0.get)
    da = {c: d for c, d in bfs_distances(grid, a).items() if ok(c)}
    b = max(da, key=da.get)
    grid[a] = UP
    grid[b] = DOWN
    return a, b


def trim_walls(grid: Grid) -> int:
    """Walls not touching (8-dir) any open cell (floor, door, liquid...) become VOID. Returns cells changed."""
    from .legend import SOLID
    changed = []
    for x, y in grid.coords():
        if grid[x, y] == WALL and not any(grid[n] not in SOLID for n in grid.neighbors(x, y, N8)):
            changed.append((x, y))
    for c in changed:
        grid[c] = VOID
    return len(changed)


def fix_doors(grid: Grid) -> int:
    """Keep a door only between two opposite walls (stricter than DCSS _check_doors,
    so a Minecraft door always has a frame). Other doors become floor. Returns doors removed."""
    from .legend import DOOR, FLOOR
    solid = lambda x, y: not grid.in_bounds(x, y) or grid[x, y] in (WALL, VOID)  # noqa: E731
    removed = 0
    for x, y in grid.coords():
        if grid[x, y] != DOOR:
            continue
        ns = solid(x, y - 1) and solid(x, y + 1) and not solid(x - 1, y) and not solid(x + 1, y)
        we = solid(x - 1, y) and solid(x + 1, y) and not solid(x, y - 1) and not solid(x, y + 1)
        if not (ns or we):
            grid[x, y] = FLOOR
            removed += 1
    return removed


def open_diagonals(grid: Grid) -> int:
    """Two floor cells touching only at a corner are not walkable in Minecraft (or 4-connected zones).
    Open one of the two walls of every such 2x2 block. Deterministic (no RNG). Returns cells opened."""
    from .legend import FLOOR, OUTDOOR
    opened = 0

    def ground(*cells):
        return OUTDOOR if any(grid[c] == OUTDOOR for c in cells) else FLOOR
    for y in range(1, grid.height - 2):
        for x in range(1, grid.width - 2):
            a, b = grid.passable(x, y), grid.passable(x + 1, y)
            c, d = grid.passable(x, y + 1), grid.passable(x + 1, y + 1)
            if a and d and not b and not c:
                grid[(x + 1, y) if (x + y) % 2 else (x, y + 1)] = ground((x, y), (x + 1, y + 1))
                opened += 1
            elif b and c and not a and not d:
                grid[(x, y) if (x + y) % 2 else (x + 1, y + 1)] = ground((x + 1, y), (x, y + 1))
                opened += 1
    return opened


def bridge_zones(grid: Grid, min_size: int = 20, max_bridges: int = 20) -> int:
    """Join zones that deep water or lava cut off from the largest zone (e.g. by a river):
    shortest path across liquid; deep water on it becomes shallow, lava becomes floor (a bridge).
    Zones smaller than min_size are left to fill_small_zones. Returns bridges built."""
    from .legend import DEEP, FLOOR, LAVA, SHALLOW
    built = 0
    for _ in range(max_bridges):
        zs = zones(grid)
        if len(zs) < 2 or len(zs[1]) < min_size:
            return built
        main = set(zs[0])
        targets = {c for z in zs[1:] if len(z) >= min_size for c in z}
        prev = {c: None for c in main}
        queue = deque(main)
        hit = None
        while queue and hit is None:
            c = queue.popleft()
            for n in grid.neighbors(*c):
                if n in prev or not (grid.passable(*n) or grid[n] in (DEEP, LAVA)):
                    continue
                prev[n] = c
                if n in targets:
                    hit = n
                    break
                queue.append(n)
        if hit is None:
            return built
        c = hit
        while c is not None:
            if grid[c] == DEEP:
                grid[c] = SHALLOW
            elif grid[c] == LAVA:
                grid[c] = FLOOR
            c = prev[c]
        built += 1
    return built
