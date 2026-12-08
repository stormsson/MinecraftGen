"""Delve caves. Port of DCSS delve (crawl-ref/source/dgn-delve.cc, algorithm by Kusigrosz) with the
presets of dat/des/builder/layout_delve.des (layout_twisted_cavern, layout_spider_delve). GPL v2+.

Params:
  ngb_min, ngb_max  a wall cell becomes floor only with this many floor neighbours (8-dir)
  connchance        % chance to allow a dig that joins two separate floor groups (loops)
  cellnum           floor cells to dig (-1 = estimate from map size)
  top               pull candidates from the newest `top` cells (1 = meandering, large = blobby)
  preset            "twisted" (3,3,0,-1,1) or "spider" (randomised); default: coin flip"""
from __future__ import annotations

import random

from ..grid import Grid
from ..legend import FLOOR, WALL
from ..rand import choose_weighted, coinflip, one_chance_in, random2, random_range, x_chance_in_y

MIN_AREA_PCT = 10.0  # minimum_map_area.NARROW_CAVES

# DCSS Compass: even indices are cardinal directions.
COMPASS = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))
DENOM = (0, 0, 8, 7, 6, 5, 5, 4, 4, 4, 3, 3)


class _Delver:
    def __init__(self, grid: Grid, rng: random.Random):
        self.g, self.rng, self.store = grid, rng, []

    def diggable(self, x, y):
        # The outer ring is DCSS's 'X' border: never dug.
        return 0 < x < self.g.width - 1 and 0 < y < self.g.height - 1 and self.g[x, y] == WALL

    def dug(self, x, y):
        return self.g.in_bounds(x, y) and self.g.passable(x, y)

    def rndpull(self, top):
        if not self.store:
            return None
        top = min(top, len(self.store))
        return self.store.pop(len(self.store) - 1 - random2(self.rng, top))

    def digcell(self, x, y):
        if not self.diggable(x, y):
            return
        self.g[x, y] = FLOOR
        order = list(range(8))
        for d in range(8, 0, -1):
            i = random2(self.rng, d)
            dx, dy = COMPASS[order[i]]
            order[i] = order[d - 1]
            if self.diggable(x + dx, y + dy):
                self.store.append((x + dx, y + dy))

    def ngb_count(self, x, y):
        return sum(self.dug(x + dx, y + dy) for dx, dy in COMPASS)

    def ngb_groups(self, x, y):
        prev2, prev = False, self.dug(x + COMPASS[0][0], y + COMPASS[0][1])
        cnt = 0
        for d in range(7, -1, -1):
            cur = self.dug(x + COMPASS[d][0], y + COMPASS[d][1])
            if cur and not prev and (d & 1 or not prev2):
                cnt += 1
            prev2, prev = prev, cur
        return 1 if prev and not cnt else cnt

    def make_seed(self):
        g = self.g
        cells = [(x, y) for x, y in g.coords() if self.diggable(x, y)]
        for x, y in cells:
            if any(self.dug(x + dx, y + dy) for dx, dy in COMPASS):
                self.store.append((x, y))
        if self.store or not cells:
            return len(cells)
        cx = sum(x for x, _ in cells) // len(cells)
        cy = sum(y for _, y in cells) // len(cells)
        self.store.append(min(cells, key=lambda c: (c[0] - cx) ** 2 + (c[1] - cy) ** 2))
        return len(cells)

    def ok(self, x, y, lo, hi, connchance):
        n = self.ngb_count(x, y)
        if n < lo or n > hi:
            return False
        return self.ngb_groups(x, y) <= 1 or x_chance_in_y(self.rng, connchance, 100)


def delve(grid: Grid, rng: random.Random, ngb_min: int = 2, ngb_max: int = 3, connchance: int = 0,
          cellnum: int = -1, top: int = 125) -> int:
    """Returns cells dug."""
    if not (1 <= ngb_min <= 4 and ngb_min <= ngb_max <= 8 and 0 <= connchance <= 100):
        raise ValueError("delve: need 1 <= ngb_min <= 4, ngb_min <= ngb_max <= 8, 0 <= connchance <= 100")
    d = _Delver(grid, rng)
    world = d.make_seed()
    if cellnum < 0:
        cellnum = world // DENOM[ngb_min + ngb_max]
    cellnum = min(cellnum, world)
    delved, retries = 0, 0
    while True:
        minseed = delved + 2 * ngb_min
        center = d.rndpull(999999)
        if center is None:
            return delved
        d.store.append(center)
        # Grow the seed with relaxed rules (ignore ngb_min, stay near the centre).
        while delved < minseed and delved < cellnum:
            c = d.rndpull(top)
            if c is None:
                break
            x, y = c
            if not d.diggable(x, y):
                continue
            if ((x - center[0]) ** 2 + (y - center[1]) ** 2 > 2 or d.ngb_count(x, y) > ngb_max
                    or (d.ngb_groups(x, y) > 1 and not x_chance_in_y(rng, connchance, 100))):
                continue
            d.digcell(x, y)
            delved += 1
        while delved < cellnum:
            c = d.rndpull(top)
            if c is None:
                break
            if d.diggable(*c) and d.ok(*c, ngb_min, ngb_max, connchance):
                d.digcell(*c)
                delved += 1
        if delved < cellnum and retries < 50:
            retries += 1
            d.make_seed()
            continue
        return delved


def spider_params(rng: random.Random) -> dict:
    """layout_spider_delve parameter roll."""
    ngb_min, ngb_max = 2, random_range(rng, 3, 6)
    if one_chance_in(rng, 5):
        ngb_max = random_range(rng, 7, 8)
    if one_chance_in(rng, 10):
        ngb_min, ngb_max = 1, random_range(rng, 5, 7)
    elif one_chance_in(rng, 20):
        ngb_min, ngb_max = 3, 4
    connchance = choose_weighted(rng, [(2, 0), (1, 5), (1, 20), (1, 50), (1, 100)])
    top = choose_weighted(rng, [(1, 1), (1, 20), (1, 125)])
    if ngb_max < 7:
        top = choose_weighted(rng, [(3, top), (1, 500), (1, 999999)])
    return dict(ngb_min=ngb_min, ngb_max=ngb_max, connchance=connchance, cellnum=-1, top=top)


TWISTED = dict(ngb_min=3, ngb_max=3, connchance=0, cellnum=-1, top=1)


def generate(width: int, height: int, rng: random.Random, preset: str | None = None, **overrides) -> Grid:
    if preset is None:
        preset = "twisted" if coinflip(rng) else "spider"
    if preset == "twisted":
        params = dict(TWISTED)
    elif preset == "spider":
        params = spider_params(rng)
    else:
        raise ValueError(f"unknown delve preset {preset!r}")
    params.update(overrides)
    grid = Grid(width, height, WALL)
    delve(grid, rng, **params)
    return grid
