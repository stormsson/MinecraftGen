"""Solvability and placement checks: pure functions on grid + markers, no Minecraft.

See docs/post-processing/checks.md. Two groups:

- the simulated walk (`walk`, `check_walk`): from '<', collect every key source in reach (key
  markers, and puzzle markers, which give the key of their color), open the locks of the colors
  held, repeat until nothing changes. Then '>' must be reached, and every required item, book and
  sign. Built on rules.locks.check_access (lock and key problems) and rules.traps.check_traps;
- cheap per-tool checks (`check_cells`): each marker on the right cell type, no two markers on a
  cell unless allowed, nothing on '<' or '>', monsters and traps far enough from '<', sign texts.

`check_level` runs them all and returns a list of problems (empty: the level is fine).
post-processing runs it after placement and retries with another seed; mcexport runs it again
as a gate before writing the datapack (--no-check skips it).

Nothing here imports YAML or jsonschema: mcexport must work without the postprocess extra.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from mccommon.grid import DOOR, bfs, can_hold_item, find, glyph, walkable
from rules.locks import check_access
from rules.traps import MIN_DIST_FROM_ENTRANCE as TRAP_SAFE
from rules.traps import check_traps

Cell = tuple[int, int]

KEY_SOURCES = ("key", "puzzle")           # markers that give the key of their `color`
MONSTER_SAFE = 10                         # default min walk distance '<' -> monster (postprocess.safe_radius)
SIGN_LINES = 4                            # a Minecraft sign shows 4 lines
FLOOR_KINDS = ("key", "chest", "book", "furnace", "crafting_table", "monster", "mob", "sign")
# kinds that may share a cell with any other marker: decoration sits on walls or the ceiling
# of a cell (decoration.py keeps floor slots free itself)
SHARES_CELL = {"decor"}
ON_ENDPOINTS = {"exit"}                   # the only kinds allowed on '<' or '>' ('exit' on '>')


@dataclass
class Walk:
    seen: set[Cell] = field(default_factory=set)     # cells reached with every key that can be had
    have: set[str] = field(default_factory=set)      # key colors collected
    order: list[str] = field(default_factory=list)   # colors in the order they were collected


def _cell(m: dict) -> Cell:
    return int(m["x"]), int(m["y"])


def walk(rows: list[str], markers: list[dict]) -> Walk:
    """The simulated player: flood fill from '<' (mccommon.grid.walkable; locked doors closed),
    pick up every key source reached, open the doors of those colors, repeat."""
    start = find(rows, "<")
    if start is None:
        return Walk()
    locks = {_cell(m): m.get("color") for m in markers if m.get("kind") == "lock"}
    sources = [(_cell(m), m.get("color")) for m in markers if m.get("kind") in KEY_SOURCES and m.get("color")]
    w = Walk()
    while True:
        closed = {p for p, c in locks.items() if c not in w.have}
        w.seen = set(bfs(rows, start, walkable, closed))
        new = sorted({c for p, c in sources if p in w.seen} - w.have, key=str)
        if not new:
            return w
        w.have |= set(new)
        w.order += new


def check_walk(rows: list[str], markers: list[dict], required: list[str] = ()) -> list[str]:
    """Reachability: locks and keys (check_access), '>' reached, every required id, book and
    sign reached. `required`: ids of required description entries (sidecar postprocess.required)."""
    problems = list(check_access(rows, markers))
    w = walk(rows, markers)
    exit_ = find(rows, ">")
    if exit_ and exit_ not in w.seen and "exit '>' cannot be reached" not in problems:
        problems.append("exit '>' cannot be reached")
    for m in markers:
        if m.get("kind") in ("book", "sign") and _cell(m) not in w.seen and not _beside(_cell(m), w.seen):
            problems.append(f"{m['kind']} {m.get('id') or ''} at {_cell(m)} cannot be reached".replace("  ", " "))
    for rid in required:
        mine = [m for m in markers if rid in (m.get("id"), m.get("source"))]
        if not mine:
            problems.append(f"required {rid!r} was not placed")
        elif not any(_cell(m) in w.seen or _beside(_cell(m), w.seen) for m in mine):
            problems.append(f"required {rid!r} at {_cell(mine[0])} cannot be reached")
    return problems


def _beside(c: Cell, seen: set[Cell]) -> bool:
    """A block on a cell the player cannot stand on (a lectern against a wall...) is still used
    from a neighbour."""
    x, y = c
    return any((x + dx, y + dy) in seen for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))


def check_cells(rows: list[str], markers: list[dict], options: dict | None = None) -> list[str]:
    """Per-tool checks that need no walk. `options`: the postprocess section of config.json
    (safe_radius)."""
    opt = options or {}
    safe = int(opt.get("safe_radius", MONSTER_SAFE))
    problems: list[str] = []
    start, exit_ = find(rows, "<"), find(rows, ">")
    dist: dict[Cell, int] = {}
    if start:
        prev = bfs(rows, start, walkable)
        for c, p in prev.items():                    # BFS order: parents come first
            dist[c] = 0 if p is None else dist[p] + 1

    by_cell: dict[Cell, list[dict]] = {}
    for m in markers:
        kind = m.get("kind")
        c = _cell(m)
        g = glyph(rows, *c)
        at = f"{kind} {m['id'] + ' ' if m.get('id') else ''}at {c}"
        by_cell.setdefault(c, []).append(m)
        if kind in FLOOR_KINDS and (not can_hold_item(g) or g == DOOR):
            problems.append(f"{at} is not on a floor cell ({g!r})")
        if kind == "exit" and g != ">":
            problems.append(f"{at} is not on '>'")
        if c in (start, exit_) and kind not in ON_ENDPOINTS:
            problems.append(f"{at} stands on {'<' if c == start else '>'}")
        if kind == "monster" and c in dist and dist[c] < safe:
            problems.append(f"{at} is {dist[c]} cells from '<' (min {safe})")
        if kind == "sign" and len(m.get("lines") or []) > SIGN_LINES:
            problems.append(f"{at} has {len(m['lines'])} lines (max {SIGN_LINES})")
    for c, ms in sorted(by_cell.items()):
        solid = [m for m in ms if m.get("kind") not in SHARES_CELL]
        if len(solid) > 1:
            problems.append(f"{len(solid)} markers on {c}: {', '.join(str(m.get('kind')) for m in solid)}")
    problems += check_traps(rows, markers)
    return problems


def check_level(rows: list[str], markers: list[dict] | None, required: list[str] = (),
                options: dict | None = None) -> list[str]:
    """Every check; problems in a stable order, without duplicates."""
    markers = list(markers or [])
    out: list[str] = []
    for p in check_cells(rows, markers, options) + check_walk(rows, markers, required):
        if p not in out:
            out.append(p)
    return out


__all__ = ["MONSTER_SAFE", "TRAP_SAFE", "Walk", "check_cells", "check_level", "check_walk", "walk"]
