"""Map analysis for post-processing: computed once, shared by every placement tool.

Pure functions on the grid (list of equal-length strings, ADR 0002 legend). No Minecraft.
See docs/post-processing/placement.md.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

Cell = tuple[int, int]

BLOCKED = set("# wlt")      # walls, void, deep water, lava, trees
DOOR = "+"
FLOORS = set(".,~^")        # plain walkable floor; markers and < > are walkable too
MARKERS = set("CMBAF")
N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))


@dataclass
class MapInfo:
    rows: list[str]
    start: Cell
    exit: Cell | None
    dist: dict[Cell, int]                 # walk distance from '<', reachable cells only
    path: set[Cell]                       # shortest path '<' -> '>' (empty without '>')
    zone: dict[Cell, int]                 # zone id per walkable non-door cell; doors split zones
    zone_cells: dict[int, list[Cell]] = field(default_factory=dict)
    prefabs: list[dict] = field(default_factory=list)   # sidecar prefab boxes with tags

    @property
    def width(self) -> int:
        return len(self.rows[0]) if self.rows else 0

    @property
    def height(self) -> int:
        return len(self.rows)

    def glyph(self, c: Cell) -> str:
        x, y = c
        return self.rows[y][x] if 0 <= y < self.height and 0 <= x < len(self.rows[y]) else " "

    def walkable(self, c: Cell) -> bool:
        return self.glyph(c) not in BLOCKED

    def openness(self, c: Cell) -> int:
        """Walkable cells among the 8 neighbours: 8 = middle of a room, 2 = corridor."""
        x, y = c
        return sum(self.walkable((x + dx, y + dy)) for dx, dy in N8)

    def start_zone(self) -> int:
        return self.zone[self.start]

    def in_prefab(self, c: Cell, tag: str) -> bool:
        x, y = c
        return any(tag in p.get("tags", []) and p["x"] <= x < p["x"] + p["width"]
                   and p["y"] <= y < p["y"] + p["height"] for p in self.prefabs)

    def wall_sides(self, c: Cell) -> list[str]:
        """Sides (n, s, e, w) of a cell that touch a wall."""
        x, y = c
        sides = {"n": (x, y - 1), "s": (x, y + 1), "e": (x + 1, y), "w": (x - 1, y)}
        return [s for s, n in sides.items() if self.glyph(n) == "#"]


def find(rows: list[str], glyph: str) -> Cell | None:
    for y, row in enumerate(rows):
        x = row.find(glyph)
        if x >= 0:
            return x, y
    return None


def _bfs(rows: list[str], start: Cell, passable) -> dict[Cell, Cell | None]:
    prev: dict[Cell, Cell | None] = {start: None}
    todo = deque([start])
    h = len(rows)
    while todo:
        x, y = todo.popleft()
        for dx, dy in N4:
            n = (x + dx, y + dy)
            if n in prev or not (0 <= n[1] < h and 0 <= n[0] < len(rows[n[1]])):
                continue
            if passable(rows[n[1]][n[0]]):
                prev[n] = (x, y)
                todo.append(n)
    return prev


def analyse(rows: list[str], meta: dict | None = None) -> MapInfo:
    meta = meta or {}
    start = find(rows, "<")
    if start is None:
        raise ValueError("map has no entrance '<'")
    exit_ = find(rows, ">")
    walk = lambda g: g not in BLOCKED  # noqa: E731
    prev = _bfs(rows, start, walk)
    dist: dict[Cell, int] = {}
    for c in prev:                      # BFS order: parents come first
        p = prev[c]
        dist[c] = 0 if p is None else dist[p] + 1
    path: set[Cell] = set()
    if exit_ in prev:
        c: Cell | None = exit_
        while c is not None:
            path.add(c)
            c = prev[c]

    zone: dict[Cell, int] = {}
    zone_cells: dict[int, list[Cell]] = {}
    for c in sorted(dist, key=lambda c: (c[1], c[0])):
        if c in zone or rows[c[1]][c[0]] == DOOR:
            continue
        zid = len(zone_cells)
        cells = list(_bfs(rows, c, lambda g: g not in BLOCKED and g != DOOR))
        for cc in cells:
            zone[cc] = zid
        zone_cells[zid] = cells
    return MapInfo(rows=rows, start=start, exit=exit_, dist=dist, path=path, zone=zone,
                   zone_cells=zone_cells, prefabs=list(meta.get("prefabs", [])))
