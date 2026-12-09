"""Colored locks: a door that opens only for a player carrying the key of its color.

This rule is a *tool*: it knows how to build a locked door and its key, not where they go.
The adventure generator decides that and writes markers in the sidecar JSON (map cell coords):

    {"kind": "lock", "x": 6, "y": 2, "color": "red"}   on a door cell ('+')
    {"kind": "key",  "x": 2, "y": 1, "color": "red"}   on a walkable floor cell

It must also make sure every key is reachable before its door: `check_access(rows, markers)`
does that check on the map grid, without Minecraft. `TOOL` describes the contract.

Build (all inside the model, so reset clears it and no exporter hook is needed):
- the door leaves become iron doors (no hand opening), framed in concrete of the color;
- a key chest holds a tripwire hook marked custom_data {mcgen_key:"<dungeon>:<color>"},
  named and colored for the player;
- under the door floor, a repeating command block removes the door when a player with the key
  (anywhere in the inventory) is near; chained blocks below play a sound and particles once.
Needs command blocks (start_teleport needs them too) and Adventure mode, so nobody digs around.

Options (export section): "locks_text": "snbt" (default, Minecraft 1.21.5+) or "json" (1.21-1.21.4),
the syntax of the key name; "locks_reach": distance in blocks (default 4).
"""
from __future__ import annotations

import json

from mccommon.grid import DOOR as DOOR_GLYPH
from mccommon.grid import bfs, can_hold_item, find, glyph, walkable
from mccommon.text import snbt_cmd, snbt_str

from .base import Rule, RuleContext, cell_blocks, command_block, floor_blocks

COLORS = ("red", "blue", "yellow", "green")
MAX_COLORS = len(COLORS)
KEY_ITEM = "minecraft:tripwire_hook"
DOOR = "minecraft:iron_door"
REACH = 4

# what the generator may use and must respect
TOOL = {
    "name": "colored_lock",
    "rule": "locks",
    "params": {"color": list(COLORS)},
    "max_per_level": MAX_COLORS,  # one lock per color
    "markers": {
        "lock": "door cell ('+'): {kind: lock, x, y, color}",
        "key": "walkable floor cell, not a door nor deep water: {kind: key, x, y, color}",
    },
    "constraints": [
        "every lock color has at least one key",
        "each key is reachable from '<' using only keys reachable before it (check_access)",
        "the exit '>' stays reachable",
    ],
}


def _markers(ctx_markers: list[dict], kind: str) -> list[dict]:
    return [m for m in ctx_markers or [] if m.get("kind") == kind]


def check_access(rows: list[str], markers: list[dict]) -> list[str]:
    """Problems with the locks of a map, empty if it is solvable. Simulates the player: walk from
    '<', pick up every reachable key, open the doors of those colors, repeat until stuck.
    Walkable: mccommon.grid.walkable (doors open unless locked, deep water swum)."""
    problems = []
    locks = {(m["x"], m["y"]): m.get("color") for m in _markers(markers, "lock")}
    # a puzzle is a key source too: its chest holds the key of its color (rules.puzzles)
    keys = [((m["x"], m["y"]), m.get("color")) for m in [*_markers(markers, "key"), *_markers(markers, "puzzle")]]
    colors = {c for c in locks.values()}
    for c in sorted(colors - {k for _, k in keys}, key=str):
        problems.append(f"no key for the {c} lock")
    if len(colors) > MAX_COLORS:
        problems.append(f"{len(colors)} lock colors, max {MAX_COLORS}")
    for (x, y), c in [*locks.items(), *keys]:
        if c not in COLORS:
            problems.append(f"unknown color {c!r} at ({x}, {y}), use {', '.join(COLORS)}")

    for (x, y), c in locks.items():
        if glyph(rows, x, y) != DOOR_GLYPH:
            problems.append(f"{c} lock at ({x}, {y}) is not on a door cell")
    for (x, y), c in keys:
        g = glyph(rows, x, y)
        if not can_hold_item(g) or g == DOOR_GLYPH:
            problems.append(f"{c} key at ({x}, {y}) is not on a floor cell")

    start = find(rows, "<")
    if start is None:
        return problems + ["no entrance '<'"]
    have: set[str] = set()
    while True:
        closed = {p for p, c in locks.items() if c not in have}   # doors still locked
        seen = set(bfs(rows, start, walkable, closed))
        new = {c for p, c in keys if p in seen} - have
        if not new:
            break
        have |= new
    for p, c in keys:
        if p not in seen:
            problems.append(f"{c} key at {p} cannot be reached")
    exit_ = find(rows, ">")
    if exit_ and exit_ not in seen:
        problems.append("exit '>' cannot be reached")
    return problems


def key_id(ctx: RuleContext, color: str) -> str:
    return f"{ctx.ident}:{color}"


def _text(ctx: RuleContext, text: str, color: str, italic: bool | None = None) -> str:
    """A text component in the syntax of the target version. Quotes, backslashes and non-ASCII
    letters (accents: "Chiave verde", "Apre la porta più alta") are escaped or kept as UTF-8."""
    if (ctx.options or {}).get("locks_text", "snbt") == "json":
        comp = {"text": text, "color": color, **({} if italic is None else {"italic": italic})}
        return snbt_cmd(json.dumps(comp, ensure_ascii=False, separators=(",", ":")))
    it = "" if italic is None else f',italic:{"true" if italic else "false"}'
    return f'{{text:{snbt_str(text)},color:"{color}"{it}}}'


def key_item(ctx: RuleContext, color: str, marker: dict | None = None) -> str:
    """Components of the key, as used in a container's Items list. The marker (key or puzzle)
    may carry the key's `name` and `lore` lines (post-processing writes them in the adventure's
    language); without them the English defaults."""
    m = marker or {}
    name = _text(ctx, m.get("name") or f"{color.capitalize()} key", color)
    lore_lines = m.get("lore") or [f"Opens the {color} door"]
    lore = ",".join(_text(ctx, line, "gray", italic=False) for line in lore_lines)
    return (f'{{Slot:13b,id:"{KEY_ITEM}",count:1,components:{{'
            f'"minecraft:custom_data":{{mcgen_key:"{key_id(ctx, color)}"}},'
            f'"minecraft:item_name":{name},"minecraft:lore":[{lore}],'
            f'"minecraft:enchantment_glint_override":true,"minecraft:max_stack_size":1}}}}')


class Locks(Rule):
    name = "locks"

    def transform(self, model, ctx: RuleContext) -> None:
        locks, keys = _markers(ctx.markers, "lock"), _markers(ctx.markers, "key")
        if not locks and not keys:
            return
        s = int((ctx.options or {}).get("scale", 1))
        colors = sorted({m.get("color") for m in locks}, key=str)
        bad = [c for c in colors if c not in COLORS]
        if bad or len(colors) > MAX_COLORS:
            model.warnings.append(f"locks: colors {colors} invalid, use up to {MAX_COLORS} of {', '.join(COLORS)}")
        for m in locks:
            color = m.get("color")
            if color not in COLORS:
                continue
            cells = set(cell_blocks(model, m, s))
            lowers = sorted(p for p, b in model.doors.items() if (p[0], p[2]) in cells and "half=lower" in b)
            if not lowers:
                model.warnings.append(f"locks: {color} lock at ({m['x']}, {m['y']}) is not on a door")
                continue
            self._lock(model, ctx, color, lowers)
        for m in keys:
            color = m.get("color")
            if color not in COLORS:
                model.warnings.append(f"locks: key color {color!r} unknown")
                continue
            if color not in colors:
                model.warnings.append(f"locks: {color} key has no lock")
            self._key(model, ctx, color, cell_blocks(model, m, s), m)

    def _lock(self, model, ctx: RuleContext, color: str, lowers: list) -> None:
        concrete = f"minecraft:{color}_concrete"
        y = lowers[0][1]                       # feet level of the door
        for x, _, z in lowers:
            for half, yy in (("lower", y), ("upper", y + 1)):
                old = model.doors[x, yy, z]
                state = old[old.index("["):] if "[" in old else f"[half={half}]"
                model.doors[x, yy, z] = DOOR + state
            for yy, role in ((y - 1, "floor"), (y + 2, "wall")):   # floor under, lintel over
                if model.roles.get((x, yy, z)) == role:
                    model.shell[x, yy, z], model.roles[x, yy, z] = concrete, "mark"
        door_cells = {(x, z) for x, _, z in lowers}
        for x, _, z in lowers:                 # side posts: wall next to a leaf, along the door row
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, z + dz)
                if n in door_cells:
                    continue
                for yy in (y, y + 1, y + 2):
                    if model.roles.get((n[0], yy, n[1])) == "wall":
                        model.shell[n[0], yy, n[1]], model.roles[n[0], yy, n[1]] = concrete, "mark"

        # command blocks under the first leaf: dx/dz of the door box relative to that block
        cx, _, cz = lowers[0]
        cy = y - 2
        xs, zs = [p[0] for p in lowers], [p[2] for p in lowers]
        box = (f"~{min(xs) - cx or ''} ~2 ~{min(zs) - cz or ''} "
               f"~{max(xs) - cx or ''} ~3 ~{max(zs) - cz or ''}")
        reach = int((ctx.options or {}).get("locks_reach", REACH))
        has_key = f'*[minecraft:custom_data~{{mcgen_key:"{key_id(ctx, color)}"}}]'
        open_cmd = (f"execute as @a[distance=..{reach}] if items entity @s container.* {has_key} "
                    f"run fill {box} minecraft:air replace {DOOR}")
        chain = [
            command_block("repeating_command_block", "down", open_cmd, auto=True),
            command_block("chain_command_block", "down",
                          "playsound minecraft:block.iron_door.open block @a[distance=..16] ~ ~2 ~ 1 1",
                          auto=True, conditional=True),
            command_block("chain_command_block", "down",
                          "particle minecraft:happy_villager ~ ~3 ~ 0.6 0.8 0.6 0 30", auto=True, conditional=True),
        ]
        for i, block in enumerate(chain):
            p = (cx, cy - i, cz)
            model.shell.pop(p, None)
            model.roles.pop(p, None)
            model.objects[p] = block

    def _key(self, model, ctx: RuleContext, color: str, cells, marker: dict | None = None) -> None:
        floors = floor_blocks(model, cells)
        if not floors:
            model.warnings.append(f"locks: {color} key cell has no floor")
            return
        x, fy, z = floors[0]
        p = (x, fy + 1, z)
        if p in model.objects:
            model.warnings.append(f"locks: {color} key replaces the object at {p}")
        model.shell.pop(p, None)
        model.roles.pop(p, None)
        model.objects[p] = f"minecraft:chest[facing=south]{{Items:[{key_item(ctx, color, marker)}]}}"
