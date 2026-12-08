"""Map grid helpers (ADR 0002 legend): what a player can walk on, where items may go, BFS.

A grid is a list of strings, one per map row; cells are (x, y) = (column, row).
"""
from __future__ import annotations

from collections import deque

Cell = tuple[int, int]

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))

BLOCKED = set("# lt")          # walls, void, lava, trees: a player cannot go there
DOOR = "+"
DEEP_WATER = "w"               # walkable (the player swims) but nothing can be placed on it
NO_ITEMS = BLOCKED | {DEEP_WATER}


def walkable(g: str) -> bool:
    """A player can reach this glyph (doors and deep water included)."""
    return g not in BLOCKED


def can_hold_item(g: str) -> bool:
    """A marker (key, chest, monster...) can stand on this glyph. Doors are walkable but are not
    floor: callers that need a plain floor check that themselves."""
    return g not in NO_ITEMS


def glyph(rows: list[str], x: int, y: int) -> str:
    """The glyph at (x, y), " " (void) out of the grid."""
    return rows[y][x] if 0 <= y < len(rows) and 0 <= x < len(rows[y]) else " "


def find(rows: list[str], g: str) -> Cell | None:
    """First cell holding glyph `g`, row by row, or None."""
    for y, row in enumerate(rows):
        x = row.find(g)
        if x >= 0:
            return x, y
    return None


def bfs(rows: list[str], start: Cell, passable, closed=frozenset()) -> dict[Cell, Cell | None]:
    """Cells reachable from `start` through glyphs where passable(glyph) is true and not through the
    `closed` cells (e.g. locked doors), with the previous cell on a shortest path (None for start).
    Dict order is BFS order."""
    prev: dict[Cell, Cell | None] = {start: None}
    todo = deque([start])
    while todo:
        x, y = todo.popleft()
        for dx, dy in N4:
            n = (x + dx, y + dy)
            if n in prev or n in closed or not (0 <= n[1] < len(rows) and 0 <= n[0] < len(rows[n[1]])):
                continue
            if passable(rows[n[1]][n[0]]):
                prev[n] = (x, y)
                todo.append(n)
    return prev


def anchor_cell(rows: list[str], mode: str) -> Cell:
    """The map cell built at the origin (export.anchor): "entrance" ('<', else the top-left
    corner), "center" or "corner"."""
    if mode == "entrance":
        return find(rows, "<") or (0, 0)
    if mode == "center":
        return (len(rows[0]) if rows else 0) // 2, len(rows) // 2
    if mode == "corner":
        return 0, 0
    raise ValueError(f"unknown anchor {mode!r} (entrance, center, corner)")
