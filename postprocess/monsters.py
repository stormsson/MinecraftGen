"""Monster placement: turns the description's monsters into `monster` markers.

Three sources:
- `content` entries with `tool: boss` (one strong named mob, far from '<' unless told otherwise;
  the marker gets `boss`, `health` and `drops`);
- `content` entries with `tool: monster` (named, with constraints);
- the `monsters: {amount, mobs}` filler.

`behind: <lock>` and `before: <lock>` (story order, hard) use the lock markers placed by the locks
step, which runs first: see `story_filter`.

Spots: free `M` anchors first, then open floor cells. Never within `safe_radius` walk cells of
'<', never next to '>', at least `spacing` cells apart. Filler prefers cells off the main path.
"""
from __future__ import annotations

import random

from mccommon.grid import bfs, walkable
from mccommon.text import mc_id

from .mapinfo import ROOM_OPENNESS, Cell, MapInfo
from .treasures import drop_stacks

GROUPS = {"none": 0, "few": 3, "some": 6, "many": 10}
SAFE_RADIUS = 10   # walk cells from '<' with no monsters
SPACING = 6        # min distance (Chebyshev, cells) between two monster spots
PUZZLE_CLEAR = 5   # no monster spot this close (Chebyshev, cells) to a puzzle's cells
MAX_COUNT = {"kids": 2, "normal": 3}   # filler mobs per spot
UNSUPPORTED = ("near",)   # not supported for monsters yet


class PlacementError(ValueError):
    pass


def _cheb(a: Cell, b: Cell) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def place_monsters(info: MapInfo, desc: dict, markers: list[dict], rng: random.Random,
                   options: dict | None = None) -> tuple[list[dict], list[str]]:
    """Returns (new marker list, warnings). Raises PlacementError for a required entry that
    cannot be placed."""
    opt = options or {}
    safe = int(opt.get("safe_radius", SAFE_RADIUS))
    spacing = int(opt.get("spacing", SPACING))
    audience = desc.get("audience", "kids")
    warnings: list[str] = []
    out = [dict(m) for m in markers]
    taken = {(m["x"], m["y"]) for m in out}
    quiet = [tuple(c) for m in out if m.get("kind") == "puzzle" for c in m.get("cells") or [(m["x"], m["y"])]]
    spots: list[Cell] = []          # monster spots placed so far

    def safe_cell(c: Cell) -> bool:
        if any(_cheb(c, q) <= PUZZLE_CLEAR for q in quiet):       # no mobs at puzzles
            return False
        if info.dist.get(c, -1) < safe:
            return False
        if info.exit is not None and _cheb(c, info.exit) <= 1:
            return False
        return all(_cheb(c, s) >= spacing for s in spots)

    anchors = [m for m in out if m.get("glyph") == "M" and "mob" not in m]

    def free_anchor_cells() -> list[Cell]:
        return [(m["x"], m["y"]) for m in anchors if "mob" not in m and safe_cell((m["x"], m["y"]))]

    def free_cells() -> list[Cell]:
        return [c for c in info.dist
                if info.glyph(c) in ".," and c not in taken and info.openness(c) >= ROOM_OPENNESS and safe_cell(c)]

    boss_anchors = [m for m in out if m.get("glyph") == "B" and "mob" not in m]

    def free_boss_cells() -> list[Cell]:
        return [(m["x"], m["y"]) for m in boss_anchors if "mob" not in m and safe_cell((m["x"], m["y"]))]

    def put(c: Cell, marker: dict) -> None:
        anchor = next((m for m in anchors + boss_anchors if (m["x"], m["y"]) == c and "mob" not in m), None)
        if anchor is not None:
            anchor.update(marker, kind="monster")
        else:
            out.append({"kind": "monster", "x": c[0], "y": c[1], **marker})
            taken.add(c)
        spots.append(c)

    # 1. named entries: bosses first (they get the best spots), then monsters
    content = desc.get("content", [])
    named = [e for e in content if e["tool"] == "boss"] + [e for e in content if e["tool"] == "monster"]
    for e in named:
        for k in UNSUPPORTED:
            if k in e:
                warnings.append(f"{e['id']}: '{k}' is not supported yet, ignored")
        boss = e["tool"] == "boss"
        story = story_filter(info, out, e, warnings)
        shape = _filter(info, e)

        def ok(c: Cell, story=story, shape=shape) -> bool:
            return story(c) and shape(c)
        if boss:
            # a B anchor of a boss prefab first; `in_room` and `path` are wishes for a boss (story
            # order stays hard): with no cell for them, any cell in its phase, with a warning
            cands = ([c for c in free_boss_cells() if ok(c)] or sorted(c for c in free_cells() if ok(c)))
            if not cands and (e.get("in_room") or e.get("path")):
                cands = sorted(c for c in free_cells() if story(c))
                if cands:
                    warnings.append(f"{e['id']}: no free cell fits 'in_room' / 'path', placed without them")
        else:
            cands = [c for c in free_anchor_cells() if ok(c)] or sorted(c for c in free_cells() if ok(c))
        cands = _by_distance(info, cands, e.get("distance", "far" if boss else None))
        if not cands:
            msg = f"{e['id']}: no free cell fits its constraints"
            if e.get("required"):
                raise PlacementError(msg)
            warnings.append(msg + ", skipped")
            continue
        marker = {"id": e["id"], "source": e["id"], "mob": mc_id(e["mob"]), "count": e.get("count", 1)}
        if "name" in e:
            marker["name"] = e["name"]
        if boss:
            marker.update(count=1, boss=True)
            if "health" in e:
                marker["health"] = e["health"]
            drops = drop_stacks(e.get("drops", []), content)
            if drops:
                marker["drops"] = drops
        put(rng.choice(cands), marker)

    # 2. filler
    filler = desc.get("monsters") or {}
    groups = GROUPS[filler.get("amount", "none")] if filler else 0
    mobs = [mc_id(m) for m in filler.get("mobs", ["zombie"])]
    max_count = MAX_COUNT.get(audience, 2)
    for i in range(groups):
        cands = free_anchor_cells()
        if not cands:
            free = sorted(free_cells())
            cands = [c for c in free if c not in info.path] or free
        if not cands:
            warnings.append(f"monsters: room for {i} of {groups} groups only")
            break
        put(rng.choice(cands), {"id": f"monsters_{i + 1}", "source": "monsters",
                                "mob": rng.choice(mobs), "count": rng.randint(1, max_count)})
    return out, warnings


def story_filter(info: MapInfo, markers: list[dict], e: dict, warnings: list[str]):
    """`behind: <lock id>` / `before: <lock id>` as a cell test, from the lock markers already
    placed (source = the lock entry id). Before L: reached from '<' with L's doors shut and every
    other door open. Behind L: reached with every door open, but not before L (and not L's own
    door cells). A lock that was not placed (optional, skipped) drops the constraint, with a
    warning. Phases: `behind: red_door, before: blue_door` is the area between the two doors."""
    tests = []
    for field in ("behind", "before"):
        ref = e.get(field)
        if not ref:
            continue
        doors = {(m["x"], m["y"]) for m in markers if m.get("kind") == "lock" and m.get("source") == ref}
        if not doors:
            warnings.append(f"{e['id']}: lock '{ref}' was not placed, '{field}' ignored")
            continue
        before = set(bfs(info.rows, info.start, walkable, doors))
        if field == "before":
            tests.append(lambda c, before=before: c in before)
        else:
            tests.append(lambda c, before=before, doors=doors: c not in before and c not in doors)
    return lambda c: all(t(c) for t in tests)


def _filter(info: MapInfo, e: dict):
    path, room = e.get("path"), e.get("in_room")

    def ok(c: Cell) -> bool:
        if path == "main" and c not in info.path:
            return False
        if path == "side" and c in info.path:
            return False
        if room and not info.in_prefab(c, room):
            return False
        return True
    return ok


def _by_distance(info: MapInfo, cands: list[Cell], distance: str | None) -> list[Cell]:
    """close: nearest third from '<'; far: farthest third."""
    if not distance or len(cands) < 3:
        return cands
    ordered = sorted(cands, key=lambda c: (info.dist[c], c))
    third = max(1, len(ordered) // 3)
    return ordered[:third] if distance == "close" else ordered[-third:]
