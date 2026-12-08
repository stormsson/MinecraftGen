"""Port of DCSS omnigrid (dat/dlua/layout/omnigrid.lua): BSP subdivision into cells with shared
borders, and group connection. GPL v2+."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .rand import coinflip, random2, random_range


@dataclass(eq=False)
class Border:
    of: "Cell"
    with_: "Cell"
    dir: int  # 0 = north, 1 = west, 2 = south, 3 = east (side of `of`)
    x1: int
    y1: int
    x2: int
    y2: int
    inverse: "Border | None" = None
    style: str | None = None
    is_wall: bool | None = None

    @property
    def len(self) -> int:
        return max(self.x2 - self.x1, self.y2 - self.y1) + 1


@dataclass(eq=False)
class Cell:
    x1: int
    y1: int
    x2: int
    y2: int
    depth: int
    borders: list = field(default_factory=list)
    group: "Group | None" = None
    borders_left: int = 0
    link_to: "Group | None" = None


class Group(list):
    """A list of cells; identity-hashed."""
    __hash__ = object.__hash__

    def __eq__(self, other):
        return self is other

    would_link = False


def subdivide(rng: random.Random, x1: int, y1: int, x2: int, y2: int, minimum_size: int = 15,
              initial_chance: float = 100, level_multiplier: float = 0.8,
              guaranteed_divides: int = 1) -> list[Cell]:
    def rec(x1, y1, x2, y2, chance, depth):
        w, h = x2 - x1 + 1, y2 - y1 + 1
        can_x, can_y = w >= 2 * minimum_size, h >= 2 * minimum_size
        split = can_x or can_y
        if depth >= guaranteed_divides and random2(rng, 100) >= chance:
            split = False
        if not split:
            return [Cell(x1, y1, x2, y2, depth)]
        axis = "x" if not can_y else "y" if not can_x else ("y" if coinflip(rng) else "x")
        nc = chance * level_multiplier
        out = []
        if axis == "x":
            pos = random_range(rng, minimum_size, w - minimum_size)
            ra, rb = rec(x1, y1, x1 + pos - 1, y2, nc, depth + 1), rec(x1 + pos, y1, x2, y2, nc, depth + 1)
            for a in ra:
                if a.x2 != x1 + pos - 1:
                    continue
                for b in rb:
                    if b.x1 != x1 + pos:
                        continue
                    by1, by2 = max(a.y1, b.y1), min(a.y2, b.y2)
                    if by1 <= by2:
                        _link(a, b, Border(a, b, 3, a.x2, by1, a.x2, by2), Border(b, a, 1, b.x1, by1, b.x1, by2))
        else:
            pos = random_range(rng, minimum_size, h - minimum_size)
            ra, rb = rec(x1, y1, x2, y1 + pos - 1, nc, depth + 1), rec(x1, y1 + pos, x2, y2, nc, depth + 1)
            for a in ra:
                if a.y2 != y1 + pos - 1:
                    continue
                for b in rb:
                    if b.y1 != y1 + pos:
                        continue
                    bx1, bx2 = max(a.x1, b.x1), min(a.x2, b.x2)
                    if bx1 <= bx2:
                        _link(a, b, Border(a, b, 2, bx1, a.y2, bx2, a.y2), Border(b, a, 0, bx1, b.y1, bx2, b.y1))
        out += ra + rb
        return out

    return rec(x1, y1, x2, y2, initial_chance, 0)


def _link(a: Cell, b: Cell, ba: Border, bb: Border) -> None:
    ba.inverse, bb.inverse = bb, ba
    a.borders.append(ba)
    b.borders.append(bb)


def make_groups(cells: list[Cell]) -> list[Group]:
    groups = []
    for c in cells:
        g = Group([c])
        c.group, c.borders_left = g, len(c.borders)
        groups.append(g)
    return groups


def merge(groups: list[Group], a: Group, b: Group) -> None:
    if a is b:
        return
    for c in b:
        c.group = a
        a.append(c)
    groups.remove(b)


def weighted_from(rng: random.Random, weight, items):
    """DCSS util.random_weighted_from: reservoir pick; weight 0 never chosen."""
    total, chosen = 0, None
    for it in items:
        w = weight(it)
        total += w
        if w > 0 and random2(rng, total) < w:
            chosen = it
    return chosen


def connect(rng: random.Random, cells: list[Cell], group_weight, cell_weight, border_weight,
            style: str = "open", max_iterations: int = 500, min_groups: int = 1) -> list[Group]:
    groups = make_groups(cells)
    for _ in range(max_iterations):
        group = weighted_from(rng, group_weight, list(groups))
        if group is None:
            break
        cell = weighted_from(rng, cell_weight, group)
        border = cell and weighted_from(rng, border_weight, cell.borders)
        if border:
            if border.style is None:
                cell.borders_left -= 1
                border.with_.borders_left -= 1
            border.style = border.inverse.style = style
            if group is not border.with_.group:
                merge(groups, group, border.with_.group)
        if len(groups) <= min_groups:
            break
    return groups
