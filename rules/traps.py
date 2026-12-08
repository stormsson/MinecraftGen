"""Traps (tool `trap`): one-cell traps on '^' cells, from sidecar markers.

This rule is a *tool*: it builds what the markers say and decides nothing about where.

    {"kind": "trap", "x": 7, "y": 2, "type": "dart_plate", "ammo": "wind_charge"}

Types (see docs/design/traps/):
  dart_plate   pressure plates on the whole cell; a dispenser in the wall next to each plate fires
               `ammo` (wind_charge, arrow) across the cell. No wiring: plate and dispenser touch.
  potion       same, the dispensers throw splash potions of `effect` (slowness, weakness, ...).
  tripwire     string across the cell between two hooks set in the walls; dispensers next to the
               hooks fire `ammo` across the cell. Needs walls on two opposite sides.
  checkpoint   plates on the whole cell; under each, a command block shows a title and teleports
               the player to the cell `target` [x, y].
  sculk        a sculk sensor set in the wall: walking near it (not sneaking) gives `effect`
               (default darkness) through a command block behind it. No Warden.
  powder_snow  the cell floor becomes powder snow: the player sinks one block and slows down.

A marker without `type` gets DEFAULT. Blocks go into the model (transform), so the normal build
places them and reset clears them. Plates and strings are fixups: they are placed after every
other block, so nothing fires during the build and hooks see their string.
"""
from __future__ import annotations

from collections import deque

from .base import Rule, RuleContext

TYPES = ("dart_plate", "potion", "tripwire", "checkpoint", "sculk", "powder_snow")
DEFAULT = {"type": "dart_plate", "ammo": "wind_charge"}
AMMO = {"wind_charge": 64, "arrow": 64}   # item -> max stack size
EFFECTS = ("slowness", "weakness", "poison", "blindness", "darkness", "levitation", "nausea")
MIN_DIST_FROM_ENTRANCE = 3   # cells (walking distance)
PLATE = "minecraft:stone_pressure_plate"
SIDES = {(0, -1): "north", (0, 1): "south", (-1, 0): "west", (1, 0): "east"}
OPPOSITE = {"north": "south", "south": "north", "east": "west", "west": "east"}

TOOL = {
    "name": "trap",
    "rule": "traps",
    "params": {"type": list(TYPES), "ammo": list(AMMO), "effect": list(EFFECTS),
               "target": "checkpoint only: map cell [x, y] the player is sent back to"},
    "markers": {"trap": "'^' cell: {kind: trap, x, y, type, ammo | effect | target}"},
    "constraints": [
        "on a '^' cell",
        f"at least {MIN_DIST_FROM_ENTRANCE} cells walking distance from '<'",
        "dart_plate, potion, sculk: a wall next to the cell",
        "tripwire: walls on two opposite sides (a 1-wide corridor)",
        "checkpoint: target is a walkable cell",
    ],
}

WALKABLE = set(".,<>^+CMBAF~")


def _traps(markers: list[dict] | None) -> list[dict]:
    return [{**DEFAULT, **m} if "type" not in m else m for m in markers or [] if m.get("kind") == "trap"]


def check_traps(rows: list[str], markers: list[dict]) -> list[str]:
    """Problems with the trap markers of a map, empty if all can be built (no Minecraft needed)."""
    def glyph(x: int, y: int) -> str:
        return rows[y][x] if 0 <= y < len(rows) and 0 <= x < len(rows[y]) else " "

    def wall(x: int, y: int) -> bool:
        return glyph(x, y) == "#"

    start = next(((r.index("<"), y) for y, r in enumerate(rows) if "<" in r), None)
    dist: dict[tuple[int, int], int] = {}
    if start:
        dist[start] = 0
        todo = deque([start])
        while todo:
            x, y = todo.popleft()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (nx, ny) not in dist and glyph(nx, ny) in WALKABLE:
                    dist[nx, ny] = dist[x, y] + 1
                    todo.append((nx, ny))
    problems = []
    for m in _traps(markers):
        x, y, t = int(m["x"]), int(m["y"]), m.get("type")
        at = f"{t} trap at ({x}, {y})"
        if t not in TYPES:
            problems.append(f"{at}: unknown type, use {', '.join(TYPES)}")
            continue
        if glyph(x, y) != "^":
            problems.append(f"{at} is not on a '^' cell")
        if (x, y) in dist and dist[x, y] < MIN_DIST_FROM_ENTRANCE:
            problems.append(f"{at} is too close to '<'")
        walls = {d for d in SIDES if wall(x + d[0], y + d[1])}
        if t in ("dart_plate", "potion", "sculk") and not walls:
            problems.append(f"{at} has no wall next to it")
        if t == "tripwire" and not ({(0, -1), (0, 1)} <= walls or {(-1, 0), (1, 0)} <= walls):
            problems.append(f"{at} needs walls on two opposite sides")
        if t in ("dart_plate", "tripwire") and m.get("ammo", DEFAULT["ammo"]) not in AMMO:
            problems.append(f"{at}: unknown ammo {m.get('ammo')!r}, use {', '.join(AMMO)}")
        if t == "potion" and m.get("effect", "slowness") not in EFFECTS:
            problems.append(f"{at}: unknown effect {m.get('effect')!r}")
        if t == "checkpoint":
            tg = m.get("target")
            if not (isinstance(tg, (list, tuple)) and len(tg) == 2 and glyph(*map(int, tg)) in WALKABLE - {"^"}):
                problems.append(f"{at}: target {tg!r} is not a walkable cell")
    if start is None and markers:
        problems.append("no entrance '<'")
    exit_ = next(((r.index(">"), y) for y, r in enumerate(rows) if ">" in r), None)
    if start and exit_ and exit_ not in dist:
        problems.append("exit '>' cannot be reached")
    return problems


def _items(item: str, count: int, components: str = "", slots: int = 9) -> str:
    comp = f",components:{{{components}}}" if components else ""
    return ",".join(f'{{Slot:{i}b,id:"minecraft:{item}",count:{count}{comp}}}' for i in range(slots))


def _dispenser(facing: str, items: str) -> str:
    return f"minecraft:dispenser[facing={facing}]{{Items:[{items}]}}"


def _command(block: str, facing: str, cmd: str, auto: bool = False) -> str:
    return (f"minecraft:{block}[facing={facing}]"
            f"{{Command:'{cmd}',{'auto:1b,' if auto else ''}TrackOutput:0b}}")


class Traps(Rule):
    name = "traps"

    def transform(self, model, ctx: RuleContext) -> None:
        traps = _traps(ctx.markers)
        if not traps:
            return
        self.s = int((ctx.options or {}).get("scale", 1))
        self.model = model
        for m in traps:
            t = m.get("type")
            build = getattr(self, f"_{t}", None) if t in TYPES else None
            if build is None:
                model.warnings.append(f"traps: unknown type {t!r} at ({m.get('x')}, {m.get('y')})")
                continue
            cells = self._region(int(m["x"]), int(m["y"]))
            y0 = self._floor(cells)
            if y0 is None:
                model.warnings.append(f"traps: {t} at ({m['x']}, {m['y']}) has no floor")
                continue
            warn = build(m, cells, y0)
            if warn:
                model.warnings.append(f"traps: {t} at ({m['x']}, {m['y']}): {warn}")

    # --- geometry -------------------------------------------------------------------------------

    def _region(self, cx: int, cy: int) -> list[tuple[int, int]]:
        ax, az = self.model.anchor
        x0, z0 = cx * self.s - ax, cy * self.s - az
        return [(x0 + dx, z0 + dz) for dz in range(self.s) for dx in range(self.s)]

    def _floor(self, cells) -> int | None:
        ys = [p[1] for p, r in self.model.roles.items() if (p[0], p[2]) in cells and r in ("floor", "ground", "mark")]
        return max(ys) if ys else None

    def _is_wall(self, x: int, y: int, z: int) -> bool:
        return self.model.roles.get((x, y, z)) == "wall"

    def _wall_faces(self, cells, y: int) -> list[tuple[tuple[int, int, int], str]]:
        """Wall blocks at height y touching the cell from outside, with the facing that points into the cell."""
        inside = set(cells)
        out = []
        for x, z in cells:
            for (dx, dz), side in SIDES.items():
                n = (x + dx, z + dz)
                if n not in inside and self._is_wall(n[0], y, n[1]):
                    out.append(((n[0], y, n[1]), OPPOSITE[side]))
        return out

    def _set(self, p, block: str, layer: str = "objects") -> None:
        self.model.shell.pop(p, None)
        self.model.roles.pop(p, None)
        getattr(self.model, layer)[p] = block

    def _plates(self, cells, y0: int) -> None:
        for x, z in cells:
            self._set((x, y0 + 1, z), PLATE, "fixups")

    # --- trap types -----------------------------------------------------------------------------

    def _plate_dispensers(self, cells, y0: int, items: str) -> str | None:
        """A projectile that starts inside the player's block misses (tested in game), so a plate never
        fires the dispenser next to it. Each plate fires a dispenser at head height in the wall *across*
        the cell, at least 2 blocks away: the command block under the plate puts a redstone block behind
        that dispenser for one tick (the dispenser fires on the rising edge), then the wall comes back."""
        inside = set(cells)
        head = y0 + 2
        far: dict[tuple[int, int], tuple] = {}
        for x, z in cells:
            for (dx, dz), side in SIDES.items():
                n, d = (x + dx, z + dz), 1
                while n in inside:
                    n, d = (n[0] + dx, n[1] + dz), d + 1
                if d >= 2 and self._is_wall(n[0], head, n[1]) and self._is_wall(n[0] + dx, head, n[1] + dz):
                    far[x, z] = ((n[0], head, n[1]), OPPOSITE[side], (n[0] + dx, head, n[1] + dz))
                    break
        if not far:
            return "no wall at least 2 blocks across the cell (needs export scale 2 or more)"
        behind_blocks = {}
        for disp, facing, behind in far.values():
            behind_blocks[behind] = self.model.shell.get(behind, "minecraft:stone_bricks")
            self._set(disp, _dispenser(facing, items))
        for (x, z), (_, _, (bx, by, bz)) in far.items():
            on = f"setblock ~{bx - x} ~{by - y0} ~{bz - z} minecraft:redstone_block"
            off = f"setblock ~{bx - x} ~{by - y0 + 1} ~{bz - z} {behind_blocks[bx, by, bz]}"
            self._set((x, y0, z), _command("command_block", "down", on))
            self._set((x, y0 - 1, z), _command("chain_command_block", "down", off, auto=True))
            self._set((x, y0 + 1, z), PLATE, "fixups")
        return None

    def _dart_plate(self, m: dict, cells, y0: int) -> str | None:
        ammo = m.get("ammo", DEFAULT["ammo"])
        if ammo not in AMMO:
            return f"unknown ammo {ammo!r}"
        return self._plate_dispensers(cells, y0, _items(ammo, AMMO[ammo]))

    def _potion(self, m: dict, cells, y0: int) -> str | None:
        effect = m.get("effect", "slowness")
        comp = f'"minecraft:potion_contents":{{potion:"minecraft:{effect}"}}'
        return self._plate_dispensers(cells, y0, _items("splash_potion", 1, comp))

    def _tripwire(self, m: dict, cells, y0: int) -> str | None:
        ammo = m.get("ammo", DEFAULT["ammo"])
        if ammo not in AMMO:
            return f"unknown ammo {ammo!r}"
        y = y0 + 1
        xs, zs = sorted({c[0] for c in cells}), sorted({c[1] for c in cells})
        # string runs N-S when walls are north and south of the cell, else E-W
        if self._is_wall(xs[0], y, zs[0] - 1) and self._is_wall(xs[0], y, zs[-1] + 1):
            a, b = (xs[0], y, zs[0] - 1), (xs[0], y, zs[-1] + 1)
            strings = [(xs[0], y, z) for z in zs]
            state = "north=true,south=true"
            beside = [(xs[-1] if self.s > 1 else xs[0] + 1, y, a[2]), (xs[-1] if self.s > 1 else xs[0] + 1, y, b[2])]
        elif self._is_wall(xs[0] - 1, y, zs[0]) and self._is_wall(xs[-1] + 1, y, zs[0]):
            a, b = (xs[0] - 1, y, zs[0]), (xs[-1] + 1, y, zs[0])
            strings = [(x, y, zs[0]) for x in xs]
            state = "east=true,west=true"
            beside = [(a[0], y, zs[-1] if self.s > 1 else zs[0] + 1), (b[0], y, zs[-1] if self.s > 1 else zs[0] + 1)]
        else:
            return "needs walls on two opposite sides"
        hook_a = "south" if a[2] < b[2] else "east"     # hooks face each other, into the cell
        hook_b = OPPOSITE[hook_a]
        self._set(a, f"minecraft:tripwire_hook[facing={hook_a},attached=true]")
        self._set(b, f"minecraft:tripwire_hook[facing={hook_b},attached=true]")
        items = _items(ammo, AMMO[ammo])
        for p, facing in zip(beside, (hook_a, hook_b)):
            if self._is_wall(*p):
                self._set(p, _dispenser(facing, items))
        for p in strings:
            self._set(p, f"minecraft:tripwire[attached=true,{state}]", "fixups")
        return None

    def _checkpoint(self, m: dict, cells, y0: int) -> str | None:
        tg = m.get("target")
        if not (isinstance(tg, (list, tuple)) and len(tg) == 2):
            return f"target {tg!r} must be [x, y]"
        tcells = self._region(int(tg[0]), int(tg[1]))
        ty = self._floor(tcells)
        if ty is None:
            return f"target {tg!r} has no floor"
        tx = tcells[0][0] + self.s / 2          # centre of the target cell
        tz = tcells[0][1] + self.s / 2
        for x, z in cells:
            # impulse block under the plate (title), chain block under it (teleport). Command blocks run
            # at their block centre (x+.5, y+.5, z+.5), so offsets are from the chain block's centre.
            dx, dy, dz = tx - (x + 0.5), (ty + 1) - (y0 - 0.5), tz - (z + 0.5)
            self._set((x, y0, z), _command("command_block", "down",
                                           f'title @a[distance=..2] title {{text:"Try again!",color:"gold"}}'))
            self._set((x, y0 - 1, z), _command("chain_command_block", "down",
                                               f"tp @a[distance=..3] ~{dx:g} ~{dy:g} ~{dz:g}", auto=True))
        self._plates(cells, y0)
        return None

    def _sculk(self, m: dict, cells, y0: int) -> str | None:
        effect = m.get("effect", "darkness")
        faces = self._wall_faces(cells, y0 + 1)
        if not faces:
            return "no wall next to the cell"
        (x, y, z), facing = faces[0]
        dx, dz = next(d for d, s in SIDES.items() if s == facing)
        behind = (x - dx, y, z - dz)                    # the outer wall block
        self._set((x, y, z), "minecraft:sculk_sensor")
        cmd = f"effect give @a[distance=..4] minecraft:{effect} 6 0"
        self._set(behind, _command("command_block", facing, cmd))
        return None

    def _powder_snow(self, m: dict, cells, y0: int) -> str | None:
        for x, z in cells:
            self._set((x, y0, z), "minecraft:powder_snow")
        return None
