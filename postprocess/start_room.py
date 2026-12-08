"""First room: a lectern with the intro book and a chest with the starting kit, in the room of '<'.

Book: `start.book`, or, without it, one page made of `story.intro`. Kit: `start.kit`.
Cells: the walkable floor cells nearest to '<' (walk distance) that touch a wall, so both are in
sight on arrival. The block stands against the wall, so a corridor stays passable.
Kept clear: '<' itself and the line where the underground rule will carve its staircase (the
direction with the longest open run from '<', the first in north, east, south, west order).
"""
from __future__ import annotations

import random

from mccommon.text import mc_id

from .mapinfo import Cell, MapInfo

STAIR_STOP = set("# wlt+")   # stops the staircase run: walls, void, deep water, lava, trees, doors
                             # (not the walk set: a player swims across 'w', the staircase does not)
STAIR_RUN = 3      # cells the underground staircase may use, from '<' outwards
FAR = 15           # give up beyond this walk distance from '<'
DIRS = ((0, -1), (1, 0), (0, 1), (-1, 0))   # north, east, south, west: rules/underground.py order


def stair_cells(info: MapInfo) -> set[Cell]:
    sx, sy = info.start
    runs = {}
    for dx, dy in DIRS:
        n = 0
        while n < STAIR_RUN and info.glyph((sx + dx * (n + 1), sy + dy * (n + 1))) not in STAIR_STOP:
            n += 1
        runs[dx, dy] = n
    best = max(runs.values())
    first = next(d for d in DIRS if runs[d] == best)          # max() in underground keeps the first
    dirs = [first] if best == STAIR_RUN else [d for d in DIRS if runs[d] == best]  # short runs: unsure
    return {(sx + dx * k, sy + dy * k) for dx, dy in dirs for k in range(1, STAIR_RUN + 2)}


def _book(desc: dict) -> dict | None:
    start = desc.get("start") or {}
    if "book" in start:
        b = start["book"]
        return {"title": b.get("title", desc["title"][:32]), "author": b.get("author", "Unknown"),
                "pages": list(b["pages"])}
    intro = (desc.get("story") or {}).get("intro")
    if intro:
        return {"title": desc["title"][:32], "author": "Unknown", "pages": [" ".join(intro)]}
    return None


MAP_NAME = "Dungeon map"


def kit_stacks(stack: dict) -> list[dict]:
    """A description stack as chest stacks. With `potion`, the item gets potion_contents, and a
    potion (max stack size 1) is split into `count` stacks of 1."""
    item, count = mc_id(stack["item"]), stack.get("count", 1)
    if "potion" not in stack:
        return [{**stack, "item": item, "count": count}]
    comps = {"minecraft:potion_contents": {"potion": mc_id(stack["potion"])}}
    if item.endswith("potion"):
        return [{"item": item, "count": 1, "components": comps} for _ in range(count)]
    return [{"item": item, "count": count, "components": comps}]


def map_stack(map_id: int) -> dict:
    return {"item": "minecraft:filled_map", "count": 1,
            "components": {"minecraft:map_id": map_id, "minecraft:item_name": MAP_NAME}}


def place_start_room(info: MapInfo, desc: dict, markers: list[dict],
                     rng: random.Random, map_id: int | None = None) -> tuple[list[dict], list[str]]:
    """map_id: id of the floor-plan map (postprocess.dungeon_map) to add to the kit, if any."""
    book = _book(desc)
    kit = [k for s in (desc.get("start") or {}).get("kit") or [] for k in kit_stacks(s)]
    if map_id is not None:
        kit.append(map_stack(map_id))
    out = [dict(m) for m in markers]
    if not book and not kit:
        return out, []
    taken = {(m["x"], m["y"]) for m in out}
    stairs = stair_cells(info)

    def ok(c: Cell) -> bool:
        return (c != info.start and c not in stairs and c not in taken
                and info.glyph(c) in ".," and bool(info.wall_sides(c)))

    need = [k for k, v in (("book", book), ("kit", kit)) if v]
    # nearest wall cells first: the player sees them on arrival
    cands = sorted((c for c in info.dist if info.dist[c] <= FAR and ok(c)),
                   key=lambda c: (info.dist[c], rng.random()))
    if len(cands) < len(need):
        return out, [f"start room: no wall cell near '<' for the {' and '.join(need)}, skipped"]
    placed = list(zip(need, cands))
    for what, c in placed:
        wall = info.wall_sides(c)[0]
        if what == "book":
            out.append({"kind": "book", "id": "start_book", "source": "start.book", "x": c[0], "y": c[1],
                        "in": "lectern", "wall": wall, **book})
        else:
            out.append({"kind": "chest", "id": "start_kit", "source": "start.kit", "x": c[0], "y": c[1],
                        "wall": wall, "refill": "death", "items": [{**s, "item": mc_id(s["item"]), "count": s.get("count", 1)}
                                                for s in kit]})
    return out, []
