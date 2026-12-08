"""Prefabs (DCSS vaults / minivaults, simplified).

File format: `mcgen/prefabs/*.des`, a subset of DCSS `.des`:

    NAME:   treasure_room
    TAGS:   treasure no_rotate
    WEIGHT: 10
    SUBST:  ? = #.
    MAP
    ###@###
    #..C..#
    #######
    ENDMAP

TAGS are free words; no_rotate, no_hmirror, no_vmirror are honoured. WEIGHT defaults to 10.
SUBST: each key glyph becomes one of the glyphs on the right, per cell; weights as "? = #:1 .:3".
Outside MAP, empty lines and lines starting with "# " are comments.
Map glyphs: the ADR 0002 legend and markers, plus
    ' '  transparent: the layout below is kept
    '@'  exit: becomes floor and is linked to the layout

Placement is a port of maps.cc `_find_minivault_place` + dungeon.cc `_pick_float_exits` /
`_connect_vault_exit` (join_the_dots from each exit to the nearest open cell).
"""
from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from .grid import N4, N8, Grid
from .legend import DEEP, DOOR, FLOOR, GLYPHS, LAVA, MARKERS, OUTDOOR, PASSABLE, SHALLOW, SOLID, TREE, VOID, WALL
from .rand import choose_weighted, coinflip, random_range

EXIT = "@"
TRANSPARENT = " "
PREFAB_DIR = Path(__file__).with_name("prefabs")
MAPGEN_BORDER = 2


@dataclass
class Prefab:
    name: str
    lines: list[str]
    tags: set[str] = field(default_factory=set)
    weight: int = 10
    subst: list[tuple[str, list[tuple[int, str]]]] = field(default_factory=list)
    source: str = ""

    @property
    def size(self) -> tuple[int, int]:
        return max(len(line) for line in self.lines), len(self.lines)


@dataclass
class Placement:
    name: str
    x: int
    y: int
    width: int
    height: int
    transform: str
    tags: list[str]
    exits: list[tuple[int, int]]


# ---------------------------------------------------------------- loading

def _parse_subst(text: str, where: str) -> tuple[str, list[tuple[int, str]]]:
    keys, sep, rhs = text.partition("=")
    keys = keys.strip()
    if not sep or not keys:
        raise ValueError(f"{where}: bad SUBST {text!r}")
    choices = []
    for tok in rhs.split():
        if ":" in tok and len(tok) > 2 and tok[1] == ":":
            choices.append((int(tok[2:]), tok[0]))
        else:
            choices.extend((1, ch) for ch in tok)
    if not choices:
        raise ValueError(f"{where}: empty SUBST {text!r}")
    return keys, choices


def parse_prefabs(text: str, source: str = "<string>") -> list[Prefab]:
    result: list[Prefab] = []
    cur: dict | None = None
    in_map = False
    for no, raw in enumerate(text.splitlines(), 1):
        where = f"{source}:{no}"
        if in_map:
            if raw.strip() == "ENDMAP":
                in_map = False
                continue
            cur["lines"].append(raw.rstrip("\r"))
            continue
        line = raw.strip()
        if not line or line.startswith("# ") or line == "#":
            continue
        if line == "MAP":
            if cur is None:
                raise ValueError(f"{where}: MAP before NAME")
            in_map = True
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError(f"{where}: expected KEY: value, got {line!r}")
        key, value = key.strip().upper(), value.strip()
        if key == "NAME":
            cur = {"name": value, "lines": [], "tags": set(), "weight": 10, "subst": [], "source": where}
            result.append(cur)
        elif cur is None:
            raise ValueError(f"{where}: {key} before NAME")
        elif key == "TAGS":
            cur["tags"] |= set(value.split())
        elif key == "WEIGHT":
            cur["weight"] = int(value)
        elif key == "SUBST":
            cur["subst"].append(_parse_subst(value, where))
        else:
            raise ValueError(f"{where}: unknown key {key}")
    if in_map:
        raise ValueError(f"{source}: missing ENDMAP")
    prefabs = [Prefab(**d) for d in result]
    for p in prefabs:
        _check(p)
    return prefabs


def _check(p: Prefab) -> None:
    if not p.lines:
        raise ValueError(f"{p.source}: prefab {p.name} has no MAP")
    allowed = GLYPHS | {EXIT, TRANSPARENT} | {k for keys, _ in p.subst for k in keys}
    for y, line in enumerate(p.lines):
        for x, ch in enumerate(line):
            if ch not in allowed:
                raise ValueError(f"{p.source}: prefab {p.name}: unknown glyph {ch!r} at ({x}, {y})")
    for keys, choices in p.subst:
        for _, ch in choices:
            if ch not in GLYPHS | {EXIT, TRANSPARENT}:
                raise ValueError(f"{p.source}: prefab {p.name}: SUBST to unknown glyph {ch!r}")


_LIBRARY: dict[str, Prefab] | None = None


def library(directory: Path = PREFAB_DIR) -> dict[str, Prefab]:
    global _LIBRARY
    if _LIBRARY is None or directory != PREFAB_DIR:
        lib: dict[str, Prefab] = {}
        for path in sorted(directory.glob("*.des")):
            for p in parse_prefabs(path.read_text(encoding="utf-8"), str(path.name)):
                if p.name in lib:
                    raise ValueError(f"duplicate prefab name {p.name} ({lib[p.name].source}, {p.source})")
                lib[p.name] = p
        if directory != PREFAB_DIR:
            return lib
        _LIBRARY = lib
    return _LIBRARY


# ---------------------------------------------------------------- instancing

def apply_subst(p: Prefab, rng: random.Random) -> list[str]:
    """Each SUBST line, in order, replaces every key glyph with a weighted random choice (per cell)."""
    w = p.size[0]
    rows = [list(line.ljust(w)) for line in p.lines]
    for keys, choices in p.subst:
        for row in rows:
            for x, ch in enumerate(row):
                if ch in keys:
                    row[x] = choose_weighted(rng, choices)
    return ["".join(r) for r in rows]


def transform(lines: list[str], tags: set[str], rng: random.Random) -> tuple[list[str], str]:
    """Random mirrors and 90-degree rotation, as DCSS does for floating vaults."""
    done = []
    if "no_hmirror" not in tags and coinflip(rng):
        lines = [line[::-1] for line in lines]
        done.append("hmirror")
    if "no_vmirror" not in tags and coinflip(rng):
        lines = lines[::-1]
        done.append("vmirror")
    if "no_rotate" not in tags and coinflip(rng):
        lines = ["".join(col) for col in zip(*lines[::-1])]  # clockwise
        done.append("rotate")
    return lines, "+".join(done) or "none"


# ---------------------------------------------------------------- placement

def _may_overwrite(glyph: str, wall_ok: bool = True) -> bool:
    """maps.cc _may_overwrite_feature: floor, doors, shallow water; walls/trees only if wall_ok.
    Deep water, lava and stairs are never overwritten."""
    if glyph in (WALL, VOID, TREE):
        return wall_ok
    return glyph in (FLOOR, OUTDOOR, DOOR, SHALLOW)


def _place_ok(grid: Grid, lines: list[str], x0: int, y0: int, mask: set) -> bool:
    for dy, line in enumerate(lines):
        for dx, ch in enumerate(line):
            if ch == TRANSPARENT:
                continue
            c = (x0 + dx, y0 + dy)
            if not _may_overwrite(grid[c]):
                return False
            # also check neighbours: being next to another vault may block its exits
            if c in mask or any(n in mask for n in grid.neighbors(*c, dirs=N8)):
                return False
    return True


def _connected_place(grid: Grid, lines: list[str], x0: int, y0: int) -> bool:
    """maps.cc _connected_minivault_place: must cover at least one open cell."""
    return any(ch != TRANSPARENT and _may_overwrite(grid[x0 + dx, y0 + dy], wall_ok=False)
               for dy, line in enumerate(lines) for dx, ch in enumerate(line))


def find_place(grid: Grid, lines: list[str], rng: random.Random, mask: set,
               tries: int = 600) -> tuple[int, int] | None:
    w, h = len(lines[0]), len(lines)
    margin = MAPGEN_BORDER * 2
    if grid.width - 2 * margin < w or grid.height - 2 * margin < h:
        return None
    for _ in range(tries):
        x0 = random_range(rng, margin, grid.width - margin - w)
        y0 = random_range(rng, margin, grid.height - margin - h)
        if _place_ok(grid, lines, x0, y0, mask) and _connected_place(grid, lines, x0, y0):
            return x0, y0
    return None


def _pick_float_exits(grid: Grid, cells: set, rng: random.Random) -> list[tuple[int, int]]:
    """dungeon.cc _pick_float_exits: open cells on the edge of the vault."""
    possible = [c for c in sorted(cells)
                if grid[c] not in SOLID and any(n not in cells for n in grid.neighbors(*c))]
    n = len(possible) if len(possible) < 6 else len(possible) // 8 + 1
    n = min(n, 10)
    exits = []
    while n > 0 and possible:
        exits.append(possible.pop(rng.randrange(len(possible))))
        n -= 1
    return exits


def connect_exit(grid: Grid, exit_: tuple[int, int], mask: set, path_glyph: str) -> bool:
    """dungeon.cc _connect_vault_exit + join_the_dots: shortest path, outside any vault, from the exit
    to the nearest open cell of the layout; carve it. Deep water and lava are left to bridge_zones."""
    prev = {exit_: None}
    queue = deque([exit_])
    hit = None
    while queue and hit is None:
        c = queue.popleft()
        for n in grid.neighbors(*c):
            if n in prev or n in mask:
                continue
            x, y = n
            if x == 0 or y == 0 or x == grid.width - 1 or y == grid.height - 1:
                continue
            prev[n] = c
            if grid[n] in PASSABLE or grid[n] in (DEEP, LAVA):
                hit = n
                break
            queue.append(n)
    if hit is None:
        return False
    c = prev[hit]
    while c is not None and c != exit_:
        grid[c] = path_glyph
        for n in grid.neighbors(*c, dirs=N8):
            if grid[n] == VOID and n not in mask:
                grid[n] = WALL
        c = prev[c]
    return True


def stamp(grid: Grid, prefab: Prefab, rng: random.Random, mask: set) -> Placement | None:
    """Instance (SUBST, mirror, rotate), find a place, draw, link exits. Adds its cells to mask."""
    lines = apply_subst(prefab, rng)
    lines, how = transform(lines, prefab.tags, rng)
    pos = find_place(grid, lines, rng, mask)
    if pos is None:
        return None
    x0, y0 = pos
    cells, exits = set(), []
    for dy, line in enumerate(lines):
        for dx, ch in enumerate(line):
            if ch == TRANSPARENT:
                continue
            c = (x0 + dx, y0 + dy)
            cells.add(c)
            if ch == EXIT:
                grid[c] = FLOOR
                exits.append(c)
            else:
                grid[c] = ch
    if not exits:
        exits = _pick_float_exits(grid, cells, rng)
    mask |= cells
    path_glyph = OUTDOOR if getattr(grid, "fill", WALL) == TREE else FLOOR
    for e in exits:
        connect_exit(grid, e, mask, path_glyph)
    return Placement(prefab.name, x0, y0, len(lines[0]), len(lines), how, sorted(prefab.tags), exits)


def choose(rng: random.Random, count: int = 0, names: str | list[str] = "", tags: str | list[str] = "",
           lib: dict[str, Prefab] | None = None) -> list[Prefab]:
    """Named prefabs first, then `count` weighted random picks (no repeats) among those with any of `tags`."""
    lib = library() if lib is None else lib
    if isinstance(names, str):
        names = [n for n in names.split(",") if n]
    if isinstance(tags, str):
        tags = [t for t in tags.split(",") if t]
    picked = []
    for n in names:
        if n not in lib:
            raise KeyError(f"unknown prefab {n!r}; available: {', '.join(sorted(lib))}")
        picked.append(lib[n])
    pool = [p for p in lib.values() if p not in picked and (not tags or p.tags & set(tags))]
    for _ in range(count):
        if not pool:
            break
        p = choose_weighted(rng, [(q.weight, q) for q in pool])
        pool.remove(p)
        picked.append(p)
    return picked


def markers(grid: Grid) -> list[dict]:
    return [{"glyph": grid[c], "kind": MARKERS[grid[c]], "x": c[0], "y": c[1]}
            for c in grid.coords() if grid[c] in MARKERS]
