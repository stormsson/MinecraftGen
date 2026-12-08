"""Map analysis for post-processing: computed once, shared by every placement tool.

Pure functions on the grid (list of equal-length strings, ADR 0002 legend). No Minecraft.
See docs/post-processing/placement.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from mccommon.grid import DOOR, N8, Cell, bfs, can_hold_item, find, glyph, walkable

ROOM_OPENNESS = 5   # walkable neighbours (of 8) of a cell in a room; corridors have fewer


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
        return glyph(self.rows, *c)

    def walkable(self, c: Cell) -> bool:
        """The player can get there (deep water included: they swim)."""
        return walkable(self.glyph(c))

    def can_hold_item(self, c: Cell) -> bool:
        """A marker may stand there: walkable, not deep water."""
        return can_hold_item(self.glyph(c))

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


def analyse(rows: list[str], meta: dict | None = None) -> MapInfo:
    meta = meta or {}
    start = find(rows, "<")
    if start is None:
        raise ValueError("map has no entrance '<'")
    exit_ = find(rows, ">")
    prev = bfs(rows, start, walkable)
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
        cells = list(bfs(rows, c, lambda g: walkable(g) and g != DOOR))
        for cc in cells:
            zone[cc] = zid
        zone_cells[zid] = cells
    return MapInfo(rows=rows, start=start, exit=exit_, dist=dist, path=path, zone=zone,
                   zone_cells=zone_cells, prefabs=list(meta.get("prefabs", [])))
