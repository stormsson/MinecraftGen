"""Tool registry: what post-processing can place, who places it, who builds it, who checks it.

Two lists:

- TOOLS: one `Tool` per catalog tool (docs/post-processing/tools.md): the marker kinds it writes
  and the cell each kind must stand on, the exporter rule that builds them, an optional grid
  checker, the adventure-description tool names it answers to, and its status. The marker
  shapes are in the sidecar schema (mccommon/schema/sidecar.schema.json), one branch per kind:
  `Tool.markers` is the reference into it.
- PLACERS: the placement steps, in the order postprocess.run calls them. Each step draws from
  its own random stream (PlaceContext.rng), so the order decides which cells are still free but
  never what another step draws. Locks come right after the start room: keys need the start
  side of their doors, monsters and decoration fill what is left.

postprocess/checks.py takes cell rules and checkers from TOOLS; the docs status column must
match Tool.status (tests/test_registry.py).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

from rules.locks import check_access
from rules.traps import check_traps

from .decoration import place_decoration
from .items import place_items
from .locks import place_locks
from .mapinfo import MapInfo
from .monsters import place_monsters
from .puzzles import place_puzzle  # noqa: F401  (registers the "puzzle" key source)
from .rng import tool_rng
from .special_rooms import exit_marker, place_forge
from .start_room import place_start_room

Markers = list[dict]
Checker = Callable[[list[str], Markers], list[str]]

# cell rules for Tool.markers
FLOOR = "floor"      # a cell an item may stand on, not a door (mccommon.grid.can_hold_item)
DOOR = "door"        # '+'
TRAP = "trap"        # '^' (check_traps checks it, with the rest of the trap rules)
EXIT = "exit"        # '>'
ANY = "any"          # decoration: the slot decides (wall, ceiling, water...)


@dataclass(frozen=True)
class Tool:
    name: str
    markers: dict[str, str]                 # marker kind -> cell rule (FLOOR, DOOR, ...)
    rule: str | None                        # exporter rule that builds the markers (rules.RULES)
    status: str                             # the Status column of docs/post-processing/tools.md
    checker: Checker | None = None          # grid check: problems, empty when fine
    description: tuple[str, ...] = ()       # `tool:` values in the adventure description
    shares_cell: bool = False               # may stand on a cell with another marker


@dataclass
class PlaceContext:
    info: MapInfo
    desc: dict
    seed: int | str
    options: dict = field(default_factory=dict)   # postprocess section of config.json
    theme: str = "dungeon"
    map_id: int | None = None
    sidecar: dict = field(default_factory=dict)   # extra `postprocess` keys a step reports

    def rng(self, tool: str) -> random.Random:
        return tool_rng(self.seed, tool)


Place = Callable[[PlaceContext, Markers], "tuple[Markers, list[str]]"]


@dataclass(frozen=True)
class Placer:
    name: str
    tools: tuple[str, ...]                  # TOOLS it writes markers for
    place: Place
    places: tuple[str, ...] = ()            # description `tool:` values it places (required entries)


TOOLS: dict[str, Tool] = {t.name: t for t in (
    Tool("colored_lock", {"lock": DOOR, "key": FLOOR}, "locks", "done: placement and rule", check_access,
         description=("colored_lock",)),
    Tool("monster", {"monster": FLOOR, "mob": FLOOR}, "monsters", "done: placement and rule",
         description=("monster",)),
    Tool("book", {"book": FLOOR}, "objects", "done: placement and rule", description=("book",)),
    Tool("chest", {"chest": FLOOR}, "objects", "done: first room kit, forge, items and loot; rule"),
    Tool("furnace", {"furnace": FLOOR, "crafting_table": FLOOR}, "objects", "done: forge room and rule"),
    Tool("exit", {"exit": EXIT}, "start_teleport", "done: placement and rule"),
    Tool("sign", {"sign": FLOOR}, None, "todo", description=("sign",)),
    Tool("trap", {"trap": TRAP}, "traps", "rule done", check_traps),
    Tool("decor", {"decor": ANY}, "decor", "done", shares_cell=True),
    # boss, item and special_item write markers of other tools: `monster` and `chest`
    Tool("boss", {}, "monsters", "done: placement and rule (one drop)", description=("boss",)),
    Tool("item", {}, "objects", "done: placement and rule (in a chest or barrel)", description=("item",)),
    Tool("special_item", {}, "objects", "done: placement and rule (in a chest, or a boss drop)",
         description=("special_item",)),
    Tool("puzzle", {"puzzle": FLOOR}, "puzzles", "done: placement and rule"),
)}


def _start_room(ctx: PlaceContext, markers: Markers):
    return place_start_room(ctx.info, ctx.desc, markers, ctx.rng("start_room"), ctx.map_id)


def _locks(ctx: PlaceContext, markers: Markers):
    out, warnings = place_locks(ctx.info, ctx.desc, markers, ctx.rng("colored_lock"))
    added = sorted([m["x"], m["y"]] for m in out if m.get("kind") == "lock" and ctx.info.glyph((m["x"], m["y"])) != "+")
    if added:
        ctx.sidecar["doors_added"] = added   # postprocess writes them as '+' in the output grid
    return out, warnings


def _monsters(ctx: PlaceContext, markers: Markers):
    return place_monsters(ctx.info, ctx.desc, markers, ctx.rng("monsters"), ctx.options)


def _items(ctx: PlaceContext, markers: Markers):
    return place_items(ctx.info, ctx.desc, markers, ctx.rng("items"))


def _forge(ctx: PlaceContext, markers: Markers):
    return place_forge(ctx.info, ctx.desc, markers, ctx.seed)       # tool_rng(seed, "forge") inside


def _exit(ctx: PlaceContext, markers: Markers):
    victory = exit_marker(ctx.info, ctx.desc)
    return (markers + [victory] if victory is not None else markers), []


def _decoration(ctx: PlaceContext, markers: Markers):
    # last, with one stream per zone: never shifts what the steps above placed
    markers, digest = place_decoration(ctx.info, ctx.desc, markers, ctx.seed, ctx.theme,
                                       ctx.options.get("decor_rooms", ()))
    if digest:
        ctx.sidecar["decor_rules"] = digest
    return markers, []


PLACERS: list[Placer] = [
    Placer("start_room", ("book", "chest"), _start_room),
    Placer("locks", ("colored_lock", "puzzle"), _locks, places=("colored_lock",)),
    Placer("monsters", ("monster", "boss"), _monsters, places=("monster", "boss")),
    Placer("forge", ("furnace", "chest"), _forge),
    Placer("items", ("chest", "book", "item", "special_item"), _items, places=("item", "special_item", "book")),
    Placer("exit", ("exit",), _exit),
    Placer("decoration", ("decor",), _decoration),
]


def place_all(ctx: PlaceContext, markers: Markers) -> tuple[Markers, list[str]]:
    """Every registered placer, in order. Returns (markers, warnings)."""
    out, warnings = [dict(m) for m in markers], []
    for p in PLACERS:
        out, more = p.place(ctx, out)
        warnings += more
    return out, warnings


def placed_tools() -> tuple[str, ...]:
    """Description `tool:` values some placer handles."""
    return tuple(t for p in PLACERS for t in p.places)


def cell_rules() -> dict[str, str]:
    """Marker kind -> cell rule, from every tool."""
    return {k: rule for t in TOOLS.values() for k, rule in t.markers.items()}


def checkers() -> list[Checker]:
    return [t.checker for t in TOOLS.values() if t.checker is not None]


def kinds_sharing_cells() -> set[str]:
    return {k for t in TOOLS.values() if t.shares_cell for k in t.markers}
