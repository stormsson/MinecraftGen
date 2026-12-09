"""Map -> voxels, grouped in build phases.

Axes: map column -> +X (east), map row -> +Z (south), Y up. Y=0 is the anchor cell's floor + 1,
i.e. where the player's feet are when the function runs.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from mccommon.grid import N4, N8, anchor_cell
from mccommon.mapread import MapData

from .palette import foundation_depth, spec_for

Pos = tuple[int, int, int]


@dataclass
class Model:
    shell: dict[Pos, str] = field(default_factory=dict)    # walls, floors, air, ceiling, lights
    liquids: dict[Pos, str] = field(default_factory=dict)  # after the shell, so they sit in a basin
    objects: dict[Pos, str] = field(default_factory=dict)  # chests, altars: blocks with NBT/states
    doors: dict[Pos, str] = field(default_factory=dict)    # block states; lower halves first
    features: list[tuple[Pos, str]] = field(default_factory=list)  # place feature, last
    summons: list[tuple[Pos, str]] = field(default_factory=list)   # entities, after everything
    fixups: dict[Pos, str] = field(default_factory=dict)  # setblock after features (trees put dirt under them)
    # what each shell voxel is for, so rules can restyle it: wall, floor, ground (floor under open sky),
    # ceiling, light, air, foundation, mark (< > and marker floors), bed, stilt, stair
    roles: dict[Pos, str] = field(default_factory=dict)
    anchor_y: int = 0   # feet level of the anchor cell; rules that move the build vertically change it
    notes: dict = field(default_factory=dict)  # free data rules leave for their own hooks
    anchor: tuple[int, int] = (0, 0)
    warnings: list[str] = field(default_factory=list)

    def translated(self, dx: int, dz: int, dy: int = 0) -> "Model":
        """Copy with every voxel moved by (dx, dy, dz)."""
        def mv(p: Pos) -> Pos:
            return p[0] + dx, p[1] + dy, p[2] + dz
        return Model(
            shell={mv(p): b for p, b in self.shell.items()},
            liquids={mv(p): b for p, b in self.liquids.items()},
            objects={mv(p): b for p, b in self.objects.items()},
            doors={mv(p): b for p, b in self.doors.items()},
            features=[(mv(p), f) for p, f in self.features],
            fixups={mv(p): b for p, b in self.fixups.items()},
            roles={mv(p): r for p, r in self.roles.items()},
            anchor_y=self.anchor_y + dy, notes=dict(self.notes),
            summons=[(mv(p), e) for p, e in self.summons],
            anchor=self.anchor, warnings=list(self.warnings),
        )

    def bounds(self) -> tuple[Pos, Pos] | None:
        pts = [*self.shell, *self.liquids, *self.objects, *self.doors,
               *(p for p, _ in self.features), *(p for p, _ in self.summons)]
        if not pts:
            return None
        xs, ys, zs = zip(*pts)
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def choose_anchor(m: MapData, mode: str) -> tuple[tuple[int, int], str | None]:
    """The anchor cell (mccommon.grid.anchor_cell) and a warning when the map has no '<' to anchor on."""
    pos = anchor_cell(m.rows, mode)
    if mode == "entrance" and m.find("<") is None:
        return pos, "no '<' in map: anchored at the top-left corner"
    return pos, None


def _resolve_ceilings(m: MapData, pal: dict) -> dict[tuple[int, int], str | None]:
    """Ceiling block per non-wall, non-void cell. 'auto' cells copy the nearest fixed cell."""
    default = pal["glyphs"].get(".", {}).get("ceiling")
    out: dict[tuple[int, int], str | None] = {}
    queue: deque[tuple[int, int]] = deque()
    auto: set[tuple[int, int]] = set()
    for z in range(m.height):
        for x in range(m.width):
            spec = spec_for(pal, m.glyph(x, z))
            kind = spec["kind"]
            if kind in ("void", "wall"):
                continue
            if kind == "door":
                out[x, z] = spec["lintel"]
                continue
            ceil = spec.get("ceiling", default)
            if ceil == "auto":
                auto.add((x, z))
            else:
                out[x, z] = ceil
                queue.append((x, z))
    while queue:
        x, z = queue.popleft()
        for dx, dz in N4:
            n = (x + dx, z + dz)
            if n in auto and n not in out:
                out[n] = out[x, z]
                queue.append(n)
    for cell in auto - out.keys():
        out[cell] = default
    return out


def _lights(m: MapData, light: dict | None, ceilings: dict, eligible: set) -> set[tuple[int, int]]:
    """Cells for lights at most light["spacing"] apart, under a ceiling."""
    if not light:
        return set()
    s = int(light["spacing"])
    placed: set[tuple[int, int]] = set()
    for z in range(m.height):
        for x in range(m.width):
            if (x, z) not in eligible or ceilings.get((x, z)) is None:
                continue
            if any((x + dx, z + dz) in placed for dx in range(-s + 1, s) for dz in range(-s + 1, s)):
                continue
            placed.add((x, z))
    return placed


def _door_facing(m: MapData, pal: dict, x: int, z: int) -> str:
    def kind(gx: int, gz: int) -> str:
        return spec_for(pal, m.glyph(gx, gz))["kind"]

    def solid(gx: int, gz: int) -> bool:
        return kind(gx, gz) in ("wall", "void")

    def closed(gx: int, gz: int) -> bool:      # wall, or the next leaf of a row of doors
        return solid(gx, gz) or kind(gx, gz) == "door"
    # a row of door cells across a passage (postprocess locks close 2-3 wide openings): open on
    # the two sides the passage runs, wall or door along the row
    if not solid(x, z - 1) and not solid(x, z + 1) and closed(x - 1, z) and closed(x + 1, z) \
            and not (kind(x, z - 1) == "door" or kind(x, z + 1) == "door"):
        return "south"
    if not solid(x - 1, z) and not solid(x + 1, z) and closed(x, z - 1) and closed(x, z + 1) \
            and not (kind(x - 1, z) == "door" or kind(x + 1, z) == "door"):
        return "east"
    # walls east and west: the doorway is crossed north-south
    return "south" if solid(x - 1, z) and solid(x + 1, z) else "east"


def _hinge(facing: str, partner: tuple[int, int]) -> str:
    """Hinge of one leaf of a double door, so the pair opens from the middle.
    hinge=left is on the left of someone looking towards `facing`."""
    dx, dz = partner
    if facing == "south":           # leaves side by side along X; left of 'south' is east
        return "right" if dx > 0 else "left"
    return "left" if dz > 0 else "right"   # facing east: leaves along Z; left of 'east' is north


def scale_map(m: MapData, pal: dict, s: int) -> tuple[MapData, dict[tuple[int, int], str]]:
    """Each cell becomes an s x s block of cells (1 cell = 1 block), so a 1-cell corridor is s blocks wide.
    Markers stay once (top-left), the rest of their block is floor '.'. A door cell becomes a row of
    s door leaves across the passage (double door for s=2) plus floor behind it; returns the door
    block states (facing, hinge) for those leaves, keyed by scaled cell."""
    if s == 1:
        return m, {}
    rows: list[list[str]] = [[" "] * (m.width * s) for _ in range(m.height * s)]
    doors: dict[tuple[int, int], str] = {}
    for z in range(m.height):
        for x in range(m.width):
            g = m.glyph(x, z)
            kind = spec_for(pal, g)["kind"]
            facing = _door_facing(m, pal, x, z) if kind == "door" else ""
            for dz in range(s):
                for dx in range(s):
                    c = g
                    if kind == "object" and (dx or dz):
                        c = "."
                    elif kind == "door":
                        # facing south: passage crossed N-S, leaves along X in the first row
                        lead = dz if facing == "south" else dx
                        side = dx if facing == "south" else dz
                        if lead:
                            c = "."
                        elif s == 2:
                            partner = (1 - 2 * side, 0) if facing == "south" else (0, 1 - 2 * side)
                            doors[x * s + dx, z * s + dz] = f"facing={facing},hinge={_hinge(facing, partner)}"
                        else:
                            doors[x * s + dx, z * s + dz] = f"facing={facing}"
                    rows[z * s + dz][x * s + dx] = c
    heights = None
    if m.heights:
        heights = [[m.heights[z // s][x // s] for x in range(m.width * s)] for z in range(m.height * s)]
    return MapData(rows=["".join(r) for r in rows], heights=heights, meta=m.meta, name=m.name), doors


def build_model(m: MapData, pal: dict, anchor_mode: str = "entrance", scale: int = 1) -> Model:
    """`scale`: blocks per map cell along X and Z (export option `scale`)."""
    if scale < 1:
        raise ValueError(f"scale must be >= 1, got {scale}")
    m, door_states = scale_map(m, pal, scale)
    model = Model()
    (ax, az), warn = choose_anchor(m, anchor_mode)
    model.anchor = (ax, az)
    if warn:
        model.warnings.append(warn)
    unknown = sorted({g for row in m.rows for g in row if g not in pal["glyphs"]})
    if unknown:
        spec_for(pal, unknown[0])  # raises when unknown glyphs are not allowed
        model.warnings.append(f"glyphs {''.join(unknown)!r} not in palette: built as {pal['unknown']!r}")

    H = pal["interior_height"]
    D = foundation_depth(pal)
    base = m.offset(ax, az)
    found = pal["foundation"]
    ceilings = _resolve_ceilings(m, pal)
    lights = _lights(m, pal.get("light"), ceilings,
                     {c for c in ceilings if spec_for(pal, m.glyph(*c))["kind"] in ("floor", "liquid", "object")})
    light_block = pal["light"]["block"] if pal.get("light") else None
    fill = pal.get("fill_light")
    fills = _lights(m, fill, ceilings, {c for c in ceilings if spec_for(pal, m.glyph(*c))["kind"] == "floor"})
    fill_block = f"minecraft:light[level={int(fill.get('level', 15))}]" if fill else None

    def fy(x: int, z: int) -> int:  # floor block Y of a cell
        return m.offset(x, z) - base - 1

    def nbr_range(x: int, z: int) -> tuple[int, int]:
        ys = [fy(x, z)]
        for dx, dz in N8:
            nx, nz = x + dx, z + dz
            if 0 <= nx < m.width and 0 <= nz < m.height and spec_for(pal, m.glyph(nx, nz))["kind"] != "void":
                ys.append(fy(nx, nz))
        return min(ys), max(ys)

    for z in range(m.height):
        for x in range(m.width):
            spec = spec_for(pal, m.glyph(x, z))
            kind = spec["kind"]
            if kind == "void":
                continue
            X, Z = x - ax, z - az
            y0 = fy(x, z)
            lo, hi = nbr_range(x, z)

            def put(y: int, block: str, layer: dict = model.shell, role: str | None = None) -> None:
                layer[X, y, Z] = block
                if layer is model.shell:
                    if role:
                        model.roles[X, y, Z] = role
                    else:
                        model.roles.pop((X, y, Z), None)

            if kind == "wall":
                for y in range(lo - D, hi + H + 2):
                    put(y, spec["block"], role="wall")
                continue
            for y in range(lo - D, y0):
                put(y, found, role="foundation")
            ceil = ceilings.get((x, z))
            top = y0 + H + 1
            for y in range(y0 + 1, top):
                put(y, "minecraft:air", role="air")
            if (x, z) in fills and H >= 2:      # head height; role air: any rule may build over it
                put(y0 + 2, fill_block, role="air")
            if ceil is None:
                put(top, "minecraft:air", role="air")
            elif (x, z) in lights:
                put(top, light_block, role="light")
            else:
                put(top, ceil, role="ceiling")
            floor_role = "mark" if m.glyph(x, z) in "<>" else ("ground" if ceil is None else "floor")

            if kind == "floor":
                put(y0, spec["floor"], role=floor_role)
            elif kind == "object":
                put(y0, spec["floor"], role="mark")
                if spec.get("block"):
                    model.shell.pop((X, y0 + 1, Z), None)
                    put(y0 + 1, spec["block"], model.objects)
                if spec.get("summon"):
                    model.summons.append(((X, y0 + 1, Z), spec["summon"]))
            elif kind == "feature":
                put(y0, spec["floor"], role="ground")
                stilts = int(spec.get("stilts", 0))
                for y in range(y0 + 1, y0 + 1 + stilts):
                    put(y, spec.get("stilt_block", "minecraft:oak_log"), role="stilt")
                if stilts:  # the tree turns the block under it into dirt: put the stilt back
                    model.fixups[X, y0 + stilts, Z] = spec.get("stilt_block", "minecraft:oak_log")
                model.features.append(((X, y0 + 1 + stilts, Z), spec["feature"]))
            elif kind == "liquid":
                d = int(spec["depth"])
                put(y0 - d, spec["bed"], role="bed")
                for y in range(y0 - d + 1, y0 + 1):
                    model.shell.pop((X, y, Z), None)
                    put(y, spec["liquid"], model.liquids)
            elif kind == "door":
                put(y0, spec["floor"], role="floor")
                state = door_states.get((x, z)) or f"facing={_door_facing(m, pal, x, z)}"
                for y, half in ((y0 + 1, "lower"), (y0 + 2, "upper")):
                    model.shell.pop((X, y, Z), None)
                    put(y, f"{spec['door']}[{state},half={half}]", model.doors)
                for y in range(y0 + 3, top + 1):
                    put(y, spec["lintel"], role="wall")

    # liquids never touch void or the map edge: wall them in so they cannot flow out
    for z in range(m.height):
        for x in range(m.width):
            spec = spec_for(pal, m.glyph(x, z))
            if spec["kind"] != "liquid":
                continue
            y0 = fy(x, z)
            for dx, dz in N4:
                nx, nz = x + dx, z + dz
                inside = 0 <= nx < m.width and 0 <= nz < m.height
                if inside and spec_for(pal, m.glyph(nx, nz))["kind"] != "void":
                    continue
                for y in range(y0 - int(spec["depth"]), y0 + 1):
                    if (nx - ax, y, nz - az) not in model.shell:
                        model.shell[nx - ax, y, nz - az] = found
                        model.roles[nx - ax, y, nz - az] = "foundation"
    return model
