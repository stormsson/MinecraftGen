"""Natural layouts from noise and heightmaps. Ports from DCSS (GPL v2+):
noise_cave: layout_layer_cave (dat/des/builder/layout_caves.des)
forest:     layout_twisted_forest (dat/des/builder/layout_forest.des)
swamp:      dgn_build_swamp_level (crawl-ref/source/dgn-swamp.cc, dgn-height.cc)"""
from __future__ import annotations

import math
import random

from .. import noise as pn
from ..grid import Grid
from ..legend import DEEP, FLOOR, OUTDOOR, SHALLOW, TREE, WALL
from ..rand import coinflip, one_chance_in, random2, random_range

NOISE_CAVE_MIN_AREA = 10.0  # NARROW_CAVES
FOREST_MIN_AREA = 15.0
SWAMP_MIN_AREA = 10.0       # SWAMP


def _uniform(rng, a, b):
    return a + (b - a) * rng.random()


def _tree_border(grid: Grid) -> None:
    """Outdoor maps end in trees, not in a wall."""
    for x in range(grid.width):
        grid[x, 0] = grid[x, grid.height - 1] = TREE
    for y in range(grid.height):
        grid[0, y] = grid[grid.width - 1, y] = TREE


def _render(grid: Grid, f, result) -> None:
    for y in range(1, grid.height - 1):
        for x in range(1, grid.width - 1):
            r = result(f(x, y), x, y)
            if r is not None:
                grid[x, y] = r


def noise_cave(width: int, height: int, rng: random.Random, primary: str | None = None,
               secondary: str | None = None) -> Grid:
    """Two noise passes. primary: "twisty" | "angular"; secondary: "none" | "blobs" | "angular_rooms" | "cavern"."""
    grid = Grid(width, height, WALL)
    bord = pn.border(width, height, 8)
    if primary is None:
        primary = rng.choice(["twisty", "angular"])
    if primary == "twisty":
        limit = 0.2
        base = pn.simplex(rng, _uniform(rng, 0.5, 1), unit=False)
        f = lambda x, y: abs(base(x, y))  # noqa: E731
    else:
        limit = 0.3
        f = pn.first(pn.worley_diff(rng, _uniform(rng, 0.2, 0.4)))
    lim1 = limit
    _render(grid, lambda x, y: f(x, y) + bord(x, y) * lim1, lambda v, x, y: FLOOR if v < lim1 else WALL)

    if secondary is None:
        secondary = rng.choice(["none", "blobs", "angular_rooms", "cavern"])
    if secondary == "none":
        return grid
    if secondary == "blobs":
        limit = _uniform(rng, 0.2, 0.4)
        g = pn.simplex(rng, _uniform(rng, 0.2, 0.4))
    elif secondary == "angular_rooms":
        limit = 0.5
        wd = pn.first(pn.worley_diff(rng, _uniform(rng, 0.02, 0.1)))
        g = lambda x, y: 1 - wd(x, y)  # noqa: E731
    else:
        limit = 0.8
        dist = pn.distance(width / 2, height / 2, min(width, height) / 3)
        wd = pn.first(pn.worley_diff(rng, _uniform(rng, 0.4, 0.8)))
        g = lambda x, y: dist(x, y) + wd(x, y)  # noqa: E731
    glyph = WALL if coinflip(rng) else FLOOR
    lim2 = limit
    _render(grid, lambda x, y: g(x, y) + bord(x, y) * lim2, lambda v, x, y: glyph if v < lim2 else None)
    return grid


def forest(width: int, height: int, rng: random.Random, branch: str = "forest", depth: int = 1,
           streams: bool | None = None) -> Grid:
    """branch "forest": outdoor, the outer fill is trees (scale shrinks with depth 1-5);
    branch "dungeon": underground (DCSS D:1 version), the outer fill is rock."""
    if streams is None:
        streams = one_chance_in(rng, 4)
    if branch == "forest":
        fill, scale, ground = TREE, 0.55 - 0.05 * depth, OUTDOOR
    else:
        fill, scale, ground = WALL, 1.0, FLOOR
    grid = Grid(width, height, WALL)
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            grid[x, y] = fill

    bord = pn.border(width, height, 5)
    wd_wall = pn.first(pn.worley_diff(rng, _uniform(rng, 0.125, 0.25)))
    fwall = lambda x, y: 1 - bord(x, y) - wd_wall(x, y)  # noqa: E731
    s_base = pn.simplex(rng, 0.5, unit=False)
    fstreams = pn.distort(lambda x, y: abs(s_base(x, y)), pn.simplex(rng, 0.3, unit=False),
                          pn.simplex(rng, 0.3, unit=False), 4)
    ftree = pn.worley_diff(rng, 0.15 / scale)
    ftree = pn.distort(ftree, pn.simplex(rng, 0.4, unit=False), pn.simplex(rng, 0.4, unit=False), 6 * scale)
    ftree = pn.distort(ftree, pn.simplex(rng, 10, unit=False), pn.simplex(rng, 10, unit=False), 1.5 * scale)
    j_base = pn.simplex(rng, 100, unit=False)
    fjitter1 = lambda x, y: abs(j_base(x, y))  # noqa: E731
    coin = [coinflip(rng) for _ in range(2)]  # DCSS flips these per cell; fixed per map keeps it cheap

    def cell(v, x, y):
        if v < 0:
            return fill
        if streams:
            if pn.minmax_map(fstreams(x, y), 0.05, 0.1) < 1 - fjitter1(x, y):
                return SHALLOW
        tv, cid = ftree(x, y)
        r1, r2, r3 = (cid >> 24) & 255, (cid >> 16) & 255, (cid >> 8) & 255
        r1 /= 255
        outer, inner, plant = TREE, fill, TREE  # DCSS plant monster -> small tree
        if r1 > 0.95:
            outer, inner, plant = ground, ground, ground  # clearing
        elif r1 > 0.9:
            outer, plant = fill, (SHALLOW if coin[0] else ground)  # rock
        elif r1 > 0.8:
            outer, inner, plant = SHALLOW, DEEP, (TREE if coin[1] else ground)  # pool
        size = (r2 / 255) / 6 + 0.2
        if tv > size + 0.6:
            return inner
        if tv >= size:
            return outer
        pv = pn.minmax_map(tv, size - 0.1, size + 0.6)
        return plant if r3 > 180 and pv > fjitter1(x, y) else ground

    _render(grid, fwall, cell)
    grid.fill = fill  # pipeline fills cut-off pockets with this
    if fill == TREE:
        _tree_border(grid)
    return grid


def _random_point_from(rng, cx, cy, radius, margin, w, h):
    for _ in range(70):
        a = math.radians(random2(rng, 360))
        x, y = cx + int(radius * math.cos(a)), cy + int(radius * math.sin(a))
        if margin <= x < w - margin and margin <= y < h - margin:
            return x, y
    return None


def swamp(width: int, height: int, rng: random.Random, depth: int = 2) -> Grid:
    """Heightmap islands -> shallow water / ground / mangroves (trees). Outdoor. depth 1-4."""
    w, h = width, height
    hm = [[-19] * w for _ in range(h)]
    sd = depth - 1
    mult, margin = sd * 3, 15
    cx, cy = w // 2, h // 2
    for py in range(margin, h - margin - 1, 4):
        for px in range(margin, w - margin - 1, 4):
            c = _random_point_from(rng, px, py, 9, margin, w, h)
            if c is None:
                continue
            d = 1600 - int(math.hypot(cx - c[0], cy - c[1]) ** 2)  # coord_def::abs() is squared
            off = d * 10 // 1600
            n_points = random_range(rng, 5, 25 - mult // 2)
            radius = random_range(rng, 2, 6)
            for _ in range(n_points):
                p = _random_point_from(rng, c[0], c[1], random2(rng, 1 + radius), margin, w, h)
                if p:
                    hm[p[1]][p[0]] += random_range(rng, 8 + off, 17 + off)
    # dgn_smooth_heights(radius 1, 1 pass), in place, mirrored order as in DCSS
    xs, ys = w // 2, h // 2
    for y in range(ys - 1, -1, -1):
        for x in range(xs - 1, -1, -1):
            for qx, qy in ((x, y), (2 * xs - x - 1, y), (x, 2 * ys - y - 1), (2 * xs - x - 1, 2 * ys - y - 1)):
                tot = div = 0
                for yy in range(qy - 1, qy + 2):
                    for xx in range(qx - 1, qx + 2):
                        if 0 <= xx < w and 0 <= yy < h:
                            wt = 4 - ((qx - xx) ** 2 + (qy - yy) ** 2)
                            div += wt
                            tot += hm[yy][xx] * wt
                hm[qy][qx] = int(tot / div)
    grid = Grid(w, h, WALL)
    edge = 6
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if x < edge or y < edge or x >= w - edge or y >= h - edge:
                grid[x, y] = TREE
                continue
            v = hm[y][x]
            grid[x, y] = (SHALLOW if v > 8 - depth * 2 else OUTDOOR if v > -8
                          else SHALLOW if v > -10 else TREE)
    grid.fill = TREE
    _tree_border(grid)
    return grid
