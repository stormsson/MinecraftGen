"""Special rooms and the exit.

Exit: an `exit` marker on '>' with the victory texts. The start_teleport rule builds it: a title,
the story ending in chat, then the player goes back to the start.

Forge room (`rooms: [forge]` in the description): one room gets a furnace with coal, a crafting
table and a materials box (postprocess/treasures.py), side by side against its walls.

Which room: a zone (doors split zones, see mapinfo) that is not the start or exit zone, has
between FORGE_MIN and FORGE_MAX room cells and 3 free wall cells. Zones with no monster and off
the main path come first. The forge uses its own random generator, seeded from the
post-processing seed: adding a forge never moves a monster or the start kit.
"""
from __future__ import annotations

from .mapinfo import ROOM_OPENNESS, Cell, MapInfo
from .rng import tool_rng
from .start_room import stair_cells
from .treasures import treasure_marker

FORGE_MIN, FORGE_MAX = 9, 150    # room cells in the zone: not a corridor, not the big hall
FORGE_FUEL = {"item": "minecraft:coal", "count": 8}   # 8 coal smelt 64 items

VICTORY = {
    "en": {"title": "Victory!", "subtitle": "You found the exit!"},
    "it": {"title": "Vittoria!", "subtitle": "Hai trovato l'uscita!"},
}


def exit_marker(info: MapInfo, desc: dict) -> dict | None:
    if info.exit is None:
        return None
    texts = VICTORY.get(desc.get("language", "en"), VICTORY["en"])
    m = {"kind": "exit", "id": "exit", "source": "exit", "x": info.exit[0], "y": info.exit[1], **texts}
    ending = (desc.get("story") or {}).get("ending")
    if ending:
        m["lines"] = list(ending)
    return m


def _cheb(a: Cell, b: Cell) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def place_forge(info: MapInfo, desc: dict, markers: list[dict], seed: int) -> tuple[list[dict], list[str]]:
    out = [dict(m) for m in markers]
    if "forge" not in (desc.get("rooms") or []):
        return out, []
    rng = tool_rng(seed, "forge")
    taken = {(m["x"], m["y"]) for m in out}
    blocked = set(taken) | stair_cells(info) | {info.start}
    if info.exit:
        blocked.add(info.exit)
    for (x, y) in [c for c in info.dist if info.glyph(c) == "+"]:   # keep doors passable
        blocked |= {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)}
    mob_cells = [(m["x"], m["y"]) for m in out if m.get("kind") == "monster"]
    skip = {info.zone.get(info.start), info.zone.get(info.exit) if info.exit else None}

    options = []
    for zid in sorted(info.zone_cells):
        if zid in skip:
            continue
        cells = info.zone_cells[zid]
        room = [c for c in cells if info.openness(c) >= ROOM_OPENNESS]
        if not FORGE_MIN <= len(room) <= FORGE_MAX:
            continue
        walls = sorted(c for c in room if c not in blocked and info.glyph(c) in ".," and info.wall_sides(c))
        if len(walls) < 3:
            continue
        mobs = sum(1 for c in mob_cells if info.zone.get(c) == zid)
        on_path = any(c in info.path for c in cells)
        options.append(((mobs > 0, on_path), zid, walls))
    if not options:
        return out, ["forge: no room fits (needs 3 free wall cells), skipped"]
    best = min(o[0] for o in options)
    _, zid, walls = rng.choice([o for o in options if o[0] == best])

    first = rng.choice(walls)
    rest = sorted((c for c in walls if c != first), key=lambda c: (_cheb(c, first), c))
    furnace, table, box = first, rest[0], rest[1]
    lang = desc.get("language", "en")
    out += [
        {"kind": "furnace", "id": "forge_furnace", "source": "rooms.forge", "x": furnace[0], "y": furnace[1],
         "wall": info.wall_sides(furnace)[0], "fuel": dict(FORGE_FUEL)},
        {"kind": "crafting_table", "id": "forge_table", "source": "rooms.forge", "x": table[0], "y": table[1],
         "wall": info.wall_sides(table)[0]},
        {**treasure_marker("materials_box", lang, box[0], box[1], info.wall_sides(box)[0]),
         "id": "forge_materials_box", "source": "rooms.forge"},
    ]
    return out, []
