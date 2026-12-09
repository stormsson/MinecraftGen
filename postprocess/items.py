"""Item placement: `item`, `special_item` and `book` entries, and the `loot` filler.

Every entry becomes a container or a lectern against a room wall:
- `item`: a chest (or a barrel, `in: barrel`) with `count` of the item. `in: floor` is not built
  yet: a chest, with a warning;
- `special_item` (not `in: drop`: the boss placement hands those to its boss): a chest with the
  item, its shown name, lore lines and glint (postprocess.treasures.special_stack);
- `book`: a lectern (`in: lectern`) or a chest holding the book;
- `loot: {amount, items}`: few 3, some 5, many 8 chests, each with 2 or 3 stacks drawn from
  `items`. Free `C` anchors first, then room cells off the main path, spread out.

Markers: `chest` and `book` (rules/objects.py builds them). Cells: walkable room floor next to a
wall (the block stands against it), not next to a door, not on '<' / '>' or the entrance
staircase, not near a puzzle. Entries follow the placement constraints: `behind` / `before`
(story order, hard: postprocess.monsters.story_filter), `in_room`, `path`, `distance`, `near`.
Random stream: "<seed>:items".
"""
from __future__ import annotations

import random

from mccommon.grid import DOOR
from mccommon.text import mc_id

from .mapinfo import ROOM_OPENNESS, Cell, MapInfo
from .monsters import PlacementError, _by_distance, _filter, story_filter
from .start_room import kit_stacks, stair_cells
from .treasures import special_stack

CHESTS = {"none": 0, "few": 3, "some": 5, "many": 8}
LOOT_SPACING = 8      # min distance (Chebyshev, cells) between two loot chests
NEAR = 6              # `near`: at most this many cells from the target
PUZZLE_CLEAR = 2      # no container this close to a puzzle's cells
TOOLS = ("item", "special_item", "book")


def _cheb(a: Cell, b: Cell) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def place_items(info: MapInfo, desc: dict, markers: list[dict], rng: random.Random) -> tuple[list[dict], list[str]]:
    """Returns (markers with chest and book markers added, warnings). Raises PlacementError for a
    required entry with no cell."""
    out = [dict(m) for m in markers]
    warnings: list[str] = []
    taken = {(m["x"], m["y"]) for m in out} | stair_cells(info) | {info.start}
    if info.exit:
        taken.add(info.exit)
    for (x, y) in [c for c in info.dist if info.glyph(c) == DOOR]:       # keep doors passable
        taken |= {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)}
    quiet = [tuple(c) for m in out if m.get("kind") == "puzzle" for c in m.get("cells") or [(m["x"], m["y"])]]

    def free(c: Cell) -> bool:
        return (c not in taken and info.glyph(c) in ".," and info.openness(c) >= ROOM_OPENNESS
                and bool(info.wall_sides(c)) and all(_cheb(c, q) > PUZZLE_CLEAR for q in quiet))

    def put(c: Cell, marker: dict) -> None:
        out.append({"x": c[0], "y": c[1], "wall": info.wall_sides(c)[0], **marker})
        taken.add(c)

    content = desc.get("content", [])
    for e in [e for e in content if e["tool"] in TOOLS and e.get("in") != "drop"]:
        story = story_filter(info, out, e, warnings)
        shape = _filter(info, e)
        near = _near(out, e, warnings)
        cands = sorted(c for c in info.dist if free(c) and story(c) and shape(c) and near(c))
        cands = _by_distance(info, cands, e.get("distance"))
        if not cands:
            msg = f"{e['id']}: no free wall cell fits its constraints"
            if e.get("required"):
                raise PlacementError(msg)
            warnings.append(msg + ", skipped")
            continue
        put(rng.choice(cands), _marker(e, warnings))

    loot = desc.get("loot") or {}
    pool = list(loot.get("items", []))
    chests = CHESTS[loot.get("amount", "some")] if pool else 0
    placed: list[Cell] = []
    for i in range(chests):
        stacks = [k for s in rng.sample(pool, min(len(pool), rng.randint(2, 3))) for k in kit_stacks(s)]
        marker = {"id": f"loot_{i + 1}", "source": "loot", "items": stacks}
        anchor = next((m for m in out if m.get("kind") == "chest" and m.get("glyph") == "C" and not m.get("items")
                       and all(_cheb((m["x"], m["y"]), p) >= LOOT_SPACING for p in placed)), None)
        if anchor is not None:
            anchor.update(marker)
            placed.append((anchor["x"], anchor["y"]))
            continue
        cands = sorted(c for c in info.dist if free(c) and all(_cheb(c, p) >= LOOT_SPACING for p in placed))
        cands = [c for c in cands if c not in info.path] or cands
        if not cands:
            warnings.append(f"loot: room for {i} of {chests} chests only")
            break
        c = rng.choice(cands)
        put(c, {"kind": "chest", **marker})
        placed.append(c)
    return out, warnings


def _marker(e: dict, warnings: list[str]) -> dict:
    base = {"id": e["id"], "source": e["id"]}
    if e["tool"] == "book":
        return {"kind": "book", **base, "in": e.get("in", "lectern"), "title": e["title"],
                "author": e.get("author", "?"), "pages": list(e["pages"])}
    where = e.get("in", "chest")
    if where == "floor":
        warnings.append(f"{e['id']}: in: floor is not built yet, a chest instead")
    if e["tool"] == "special_item":
        stacks = [special_stack(e)]
    else:
        stacks = [{"item": mc_id(e["item"]), "count": e.get("count", 1)}]
    marker = {"kind": "chest", **base, "items": stacks}
    if where == "barrel":
        marker["container"] = "barrel"
    return marker


def _near(markers: list[dict], e: dict, warnings: list[str]):
    ref = e.get("near")
    if not ref:
        return lambda c: True
    targets = [(m["x"], m["y"]) for m in markers if ref in (m.get("id"), m.get("source"))]
    if not targets:
        warnings.append(f"{e['id']}: '{ref}' was not placed, 'near' ignored")
        return lambda c: True
    return lambda c: any(_cheb(c, t) <= NEAR for t in targets)
