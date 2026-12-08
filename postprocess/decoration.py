"""Decoration: decorative blocks (torches, banners, cobwebs, barrels...) by room type.

Room types are data: one YAML ruleset per type in postprocess/decor/rooms/, items in
postprocess/decor/items.yaml. This module keeps what rulesets cannot change: seeding and the
safety rules. See docs/post-processing/decoration/.

Seeding: decoration never draws from the shared post-processing generator. Each room has its own
random.Random(f"{seed}:decor:{zone_id}") (corridors and water: "{seed}:decor:corridor:{zone_id}",
"{seed}:decor:water:{zone_id}"), and every loop runs in a fixed order. Same inputs, same markers.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from mccommon.grid import DOOR, N4, N8, bfs, walkable

from .mapinfo import ROOM_OPENNESS, Cell, MapInfo
from .start_room import stair_cells

DECOR_DIR = Path(__file__).parent / "decor"
SCHEMA_DIR = Path(__file__).parent / "schema"

AMOUNT = {"none": 0.0, "few": 0.5, "some": 1.0, "many": 1.5}
SIDES = (("n", (0, -1)), ("e", (1, 0)), ("s", (0, 1)), ("w", (-1, 0)))
AWAY = {"n": "south", "s": "north", "e": "west", "w": "east"}
FACE = {"n": "north", "s": "south", "e": "east", "w": "west"}
FLOOR = set(".,")             # cells that can hold floor and wall decoration
WATER = {"~"}                 # shallow water only: deep water `w` gets no item (mccommon.grid.NO_ITEMS)
NEAR = 3                      # `near_glyph`: at most this many cells (Manhattan) from the target glyph
LAYER = {"floor_wall": "floor", "floor": "floor", "water": "floor",
         "wall_mid": "wall", "wall_high": "wall", "ceiling": "ceiling"}
DEFAULT_WHERE = {"floor_wall": "wall", "floor": "any", "wall_mid": "wall", "wall_high": "wall",
                 "ceiling": "any", "water": "water"}
WALL_SLOTS = {"floor_wall", "wall_mid", "wall_high"}
ALLOWED_WHERE = {
    "floor_wall": {"wall", "corner", "dead_end"},
    "wall_mid": {"wall", "corner", "dead_end"},
    "wall_high": {"wall", "corner", "dead_end"},
    "floor": {"wall", "corner", "center", "dead_end", "any"},
    "ceiling": {"wall", "corner", "center", "dead_end", "any"},
    "water": {"water"},
}


class DecorError(ValueError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("decoration rules: " + "; ".join(problems))


# ---------------------------------------------------------------- loading


@lru_cache(maxsize=None)
def _schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))


def _check(data, schema: str, source: str) -> list[str]:
    from jsonschema import Draft202012Validator

    errors = Draft202012Validator(_schema(schema)).iter_errors(data)
    return [f"{source}: {'/'.join(map(str, e.absolute_path)) or '(top)'}: {e.message}"
            for e in sorted(errors, key=lambda e: list(e.absolute_path))]


def _yaml(path: Path):
    import yaml

    return yaml.safe_load(path.read_text(encoding="utf-8"))


@dataclass
class Rules:
    items: dict
    rooms: list[dict]          # sorted by name
    digest: str                # short hash of items + rooms: changes when a file changes


def load_rules(extra_dirs=()) -> Rules:
    """Item catalog and rulesets: the defaults, then `extra_dirs` in order (same name replaces).
    Raises DecorError with every problem found."""
    problems: list[str] = []
    items_path = DECOR_DIR / "items.yaml"
    items = _yaml(items_path) or {}
    problems += _check(items, "decor_items.schema.json", items_path.name)
    rooms: dict[str, dict] = {}
    for d in (DECOR_DIR / "rooms", *map(Path, extra_dirs)):
        for f in sorted(Path(d).glob("*.yaml")):
            data = _yaml(f)
            errs = _check(data, "decor_room.schema.json", f.name)
            problems += errs
            if errs:
                continue
            if data["name"] != f.stem:
                problems.append(f"{f.name}: name {data['name']!r} must match the file name")
            problems += _check_items(data, items, f.name)
            rooms[data["name"]] = data
    if problems:
        raise DecorError(problems)
    ordered = [rooms[n] for n in sorted(rooms)]
    blob = json.dumps({"items": items, "rooms": ordered}, sort_keys=True).encode()
    return Rules(items=items, rooms=ordered, digest=hashlib.sha256(blob).hexdigest()[:12])


def slots(item: dict) -> list[str]:
    """The slots of a catalog item: `slot` is one name or a list, the first is the default."""
    s = item["slot"]
    return [s] if isinstance(s, str) else list(s)


def _check_items(room: dict, items: dict, source: str) -> list[str]:
    out = []
    for i, rule in enumerate(room.get("items", [])):
        item = items.get(rule["item"]) if isinstance(items, dict) else None
        if item is None:
            out.append(f"{source}: items/{i}: unknown item {rule['item']!r}")
            continue
        slot = rule.get("slot", slots(item)[0])
        if slot not in slots(item):
            out.append(f"{source}: items/{i}: {rule['item']} cannot go in slot {slot!r} ({', '.join(slots(item))})")
            continue
        where = rule.get("where", DEFAULT_WHERE[slot])
        if where not in ALLOWED_WHERE[slot]:
            out.append(f"{source}: items/{i}: where {where!r} does not fit slot {slot!r}")
        if "size" in rule and slot != "floor":
            out.append(f"{source}: items/{i}: size needs a floor item (carpet)")
    return out


# ---------------------------------------------------------------- map analysis


@dataclass
class Zone:
    id: int
    cells: list[Cell]                    # every cell of the zone, sorted (y, x)
    room: list[Cell]                     # free room cells (openness >= ROOM_OPENNESS)
    corridor: list[Cell]                 # free corridor cells
    water: list[Cell]                    # free water cells
    doors: int                           # doors touching the zone
    glyphs: dict[str, int] = field(default_factory=dict)


@dataclass
class Site:
    info: MapInfo
    theme: str
    reserved: set[Cell]
    maxd: int

    def walls(self, c: Cell) -> list[str]:
        x, y = c
        return [s for s, (dx, dy) in SIDES if self.info.glyph((x + dx, y + dy)) == "#"]

    def is_dead_end(self, c: Cell) -> bool:
        x, y = c
        return sum(self.info.walkable((x + dx, y + dy)) for dx, dy in N4) == 1

    def is_center(self, c: Cell) -> bool:
        x, y = c
        return not self.walls(c) and all(
            self.info.glyph((x + dx, y + dy)) in FLOOR and (x + dx, y + dy) not in self.reserved for dx, dy in N8)


def _reserved(info: MapInfo, markers: list[dict]) -> set[Cell]:
    out = {(int(m["x"]), int(m["y"])) for m in markers if "x" in m and "y" in m}
    out |= {(int(c[0]), int(c[1])) for m in markers for c in m.get("cells", ())}   # puzzle footprints
    out |= stair_cells(info) | {info.start}
    if info.exit:
        out.add(info.exit)
    for y, row in enumerate(info.rows):
        for x, g in enumerate(row):
            if g == DOOR:
                out.add((x, y))
                out.update((x + dx, y + dy) for dx, dy in N4)
    return out


def is_room_cell(info: MapInfo, c: Cell) -> bool:
    """In a room: open enough, or a room corner (next to a cell open on all 8 sides)."""
    if info.openness(c) >= ROOM_OPENNESS:
        return True
    x, y = c
    return any(info.walkable((x + dx, y + dy)) and info.openness((x + dx, y + dy)) == 8 for dx, dy in N8)


def _zones(info: MapInfo, reserved: set[Cell]) -> list[Zone]:
    zones = []
    for zid in sorted(info.zone_cells):
        cells = sorted(info.zone_cells[zid], key=lambda c: (c[1], c[0]))
        free = [c for c in cells if c not in reserved]
        room = [c for c in free if info.glyph(c) in FLOOR and is_room_cell(info, c)]
        corridor = [c for c in free if info.glyph(c) in FLOOR and not is_room_cell(info, c)]
        water = [c for c in free if info.glyph(c) in WATER]
        doors = {(c[0] + dx, c[1] + dy) for c in cells for dx, dy in N4
                 if info.glyph((c[0] + dx, c[1] + dy)) == DOOR}
        glyphs: dict[str, int] = {}
        for c in cells:
            g = info.glyph(c)
            glyphs[g] = glyphs.get(g, 0) + 1
        zones.append(Zone(zid, cells, room, corridor, water, len(doors), glyphs))
    return zones


def _cond(cond: dict, z: Zone, site: Site) -> bool:
    info = site.info
    for key, want in cond.items():
        if key == "start":
            ok = (info.start in z.cells) == want
        elif key == "exit":
            ok = (info.exit is not None and info.exit in z.cells) == want
        elif key == "markers":
            ok = any(z.glyphs.get(g, 0) for g in want)
        elif key == "min_markers":
            ok = all(z.glyphs.get(g, 0) >= n for g, n in want.items())
        elif key == "tags":
            ok = any(info.in_prefab(c, t) for t in want for c in z.cells)
        elif key == "themes":
            ok = site.theme in want
        elif key == "outdoor":
            ok = (z.glyphs.get(",", 0) * 2 > len(z.cells)) == want
        elif key == "dead_end":
            ok = (z.doors == 1) == want
        elif key == "min_cells":
            ok = len(z.cells) >= want
        elif key == "max_cells":
            ok = len(z.cells) <= want
        elif key == "on_path":
            ok = any(c in info.path for c in z.cells) == want
        elif key == "distance":
            near = min((info.dist[c] for c in z.cells if c in info.dist), default=0)
            ok = near * 3 <= site.maxd if want == "close" else near * 3 >= 2 * site.maxd
        else:                                     # the schema lists every key
            raise DecorError([f"unknown condition {key!r}"])
        if not ok:
            return False
    return True


def _choose(rooms: list[dict], scope: str, z: Zone, site: Site, rng: random.Random,
            allowed: set[str] | None) -> dict | None:
    cands = [r for r in rooms if r.get("enabled", True) and r.get("scope", "room") == scope
             and (not r.get("match") or any(_cond(c, z, site) for c in r["match"]))]
    if allowed is not None:
        cands = [r for r in cands if r.get("priority", 0) != 0 or r["name"] in allowed]
    if not cands:
        return None
    top = max(r.get("priority", 0) for r in cands)
    cands = [r for r in cands if r.get("priority", 0) == top]
    return rng.choices(cands, weights=[r.get("weight", 1) for r in cands])[0]


# ---------------------------------------------------------------- placement


@dataclass
class Placer:
    site: Site
    items: dict
    factor: float
    taken: set[tuple[Cell, str]] = field(default_factory=set)   # (cell, layer)
    blocking: list[tuple[Cell, int]] = field(default_factory=list)  # (cell, marker index)
    out: list[dict] = field(default_factory=list)

    def count(self, rule: dict, cells: list[Cell], rng: random.Random) -> int:
        c = rule.get("count", 1)
        if isinstance(c, int):
            n = c
        elif isinstance(c, list):
            lo, hi = sorted(c)
            n = rng.randint(lo, hi)
        else:
            of = c.get("of", "cells")
            base = len([x for x in cells if self.site.walls(x)]) if of == "wall_cells" else (
                len([x for x in cells if self.site.info.glyph(x) in WATER]) if of == "water_cells" else len(cells))
            n = max(1, math.ceil(base / c["per"])) if base else 0
        n = math.ceil(n * self.factor)
        return min(n, rule["max"]) if "max" in rule else n

    def fits(self, c: Cell, item: dict, slot: str, where: str, room_scope: bool) -> bool:
        site, info = self.site, self.site.info
        if (c, LAYER[slot]) in self.taken:
            return False
        walls = site.walls(c)
        if slot == "water":
            return info.glyph(c) in WATER
        if info.glyph(c) not in FLOOR:
            return False
        if slot in ("floor", "floor_wall") and not room_scope:
            return False                                   # corridors: wall and ceiling items only
        if slot in WALL_SLOTS and not walls:
            return False
        if where == "wall" and not walls or where == "corner" and len(walls) < 2:
            return False
        if where == "center" and not site.is_center(c):
            return False
        if where == "dead_end" and not site.is_dead_end(c):
            return False
        if item.get("blocks"):
            if c in info.path or not walls:
                return False
            if any((c[0] + dx, c[1] + dy) == b for b, _ in self.blocking for dx, dy in ((0, 0), *N8)):
                return False
        if item.get("slows") and slot != "ceiling" and (c in info.path or len(walls) < 2):
            return False
        return True

    def block(self, name: str, item: dict, rule: dict, slot: str, side: str | None, rng: random.Random) -> str:
        b = item["block"]
        if isinstance(b, dict):
            b = b.get(self.site.theme, b["default"])
        if isinstance(b, list):
            b = rng.choice(b)
        color = rule.get("color", item.get("color", "white"))
        if isinstance(color, list):
            color = rng.choice(color)
        subs = {"{away}": AWAY.get(side, "south"), "{side}": FACE.get(side, "north"), "{color}": color,
                "{hanging}": "true" if slot == "ceiling" else "false"}
        if "{n}" in b:
            subs["{n}"] = str(rng.randint(1, 4))
        if "{rot}" in b:
            subs["{rot}"] = str(rng.randrange(16))
        for k, v in subs.items():
            b = b.replace(k, v)
        return b

    def put(self, c: Cell, name: str, item: dict, rule: dict, slot: str, room: str, rng: random.Random) -> None:
        walls = self.site.walls(c)
        side = walls[0] if walls and slot != "water" else None
        m = {"kind": "decor", "x": c[0], "y": c[1], "item": name,
             "block": self.block(name, item, rule, slot, side, rng), "slot": slot}
        if side:
            m["wall"] = side
        if item.get("height", 1) > 1:
            m["height"] = item["height"]
        m["room"] = room
        self.taken.add((c, LAYER[slot]))
        if item.get("blocks"):
            self.blocking.append((c, len(self.out)))
        self.out.append(m)

    def apply(self, ruleset: dict, cells: list[Cell], rng: random.Random, room_scope: bool) -> None:
        for rule in ruleset.get("items", []):
            if "chance" in rule and rng.random() >= rule["chance"]:
                continue
            name = rule["item"]
            item = self.items[name]
            slot = rule.get("slot", slots(item)[0])
            where = rule.get("where", DEFAULT_WHERE[slot])
            n = self.count(rule, cells, rng)
            if n <= 0:
                continue
            if "size" in rule:
                self._rugs(rule, name, item, cells, n, ruleset["name"], rng)
                continue
            cands = [c for c in cells if self.fits(c, item, slot, where, room_scope)]
            if "near_glyph" in rule:
                targets = [c for c in cells_with(self.site.info, rule["near_glyph"])]
                dist = {c: min((abs(c[0] - t[0]) + abs(c[1] - t[1]) for t in targets), default=NEAR + 1)
                        for c in cands}
                cands = sorted((c for c in cands if dist[c] <= NEAR), key=lambda c: (dist[c], c[1], c[0]))
            else:
                rng.shuffle(cands)
            spacing = rule.get("spacing", 0)
            placed: list[Cell] = []
            for c in cands:
                if len(placed) >= n:
                    break
                if spacing and any(max(abs(c[0] - p[0]), abs(c[1] - p[1])) < spacing for p in placed):
                    continue
                if not self.fits(c, item, slot, where, room_scope):   # an earlier pick may block it
                    continue
                self.put(c, name, item, rule, slot, ruleset["name"], rng)
                placed.append(c)

    def _rugs(self, rule: dict, name: str, item: dict, cells: list[Cell], n: int, room: str,
              rng: random.Random) -> None:
        w, h = rule["size"]
        cellset = set(cells)

        def area(c: Cell) -> list[Cell]:
            return [(c[0] + dx, c[1] + dy) for dy in range(h) for dx in range(w)]

        def ok(c: Cell) -> bool:
            return all(a in cellset and self.fits(a, item, "floor", "center", True) for a in area(c))

        cands = [c for c in cells if ok(c)]
        rng.shuffle(cands)
        done = 0
        for c in cands:
            if done >= n:
                break
            if ok(c):
                color = rule.get("color", item.get("color", "white"))
                if isinstance(color, list):
                    color = rng.choice(color)
                for a in area(c):
                    self.put(a, name, item, {**rule, "color": color}, "floor", room, rng)
                done += 1


def cells_with(info: MapInfo, g: str) -> list[Cell]:
    return [(x, y) for y, row in enumerate(info.rows) for x, ch in enumerate(row) if ch == g]


def _keep_reachable(info: MapInfo, placer: Placer) -> None:
    """P4: drop the last blocking items until every cell reachable before is reachable again."""
    before = set(info.dist)
    drop: set[int] = set()
    blocking = list(placer.blocking)
    while blocking:
        closed = frozenset(c for c, _ in blocking)
        reach = set(bfs(info.rows, info.start, walkable, closed))
        if before - closed <= reach:
            break
        _, idx = blocking.pop()
        drop.add(idx)
    placer.out = [m for i, m in enumerate(placer.out) if i not in drop]


# ---------------------------------------------------------------- entry point


def place_decoration(info: MapInfo, desc: dict, markers: list[dict], seed: int, theme: str,
                     extra_dirs=()) -> tuple[list[dict], str | None]:
    """Returns (markers with decor markers appended, rules digest or None when turned off).
    Runs last: every cell that already has a marker is left alone."""
    cfg = desc.get("decoration") or {}
    factor = AMOUNT[cfg.get("amount", "some")]
    out = [dict(m) for m in markers]
    if factor == 0:
        return out, None
    rules = load_rules(extra_dirs)
    allowed = set(cfg["rooms"]) if cfg.get("rooms") else None
    reserved = _reserved(info, out)
    site = Site(info, theme, reserved, max(info.dist.values(), default=0))
    placer = Placer(site, rules.items, factor)
    for z in _zones(info, reserved):
        if z.room:
            rng = random.Random(f"{seed}:decor:{z.id}")
            rs = _choose(rules.rooms, "room", z, site, rng, allowed)
            if rs:
                placer.apply(rs, z.room, rng, True)
        for scope, cells in (("corridor", z.corridor), ("water", z.water)):
            if cells:
                rng = random.Random(f"{seed}:decor:{scope}:{z.id}")
                rs = _choose(rules.rooms, scope, z, site, rng, None)
                if rs:
                    placer.apply(rs, cells, rng, False)
    _keep_reachable(info, placer)
    return out + placer.out, rules.digest
