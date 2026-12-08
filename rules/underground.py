"""Underground dungeons: built below the surface, reached by a staircase from '<'.

- Applies to maps without open-sky cells (`,` floors, trees); override with export.underground
  ("auto", true, false).
- The whole build moves down so `cover` blocks of ground (default 2, the surface block under the
  player's feet included) stay above its top.
- A straight staircase, as wide as the '<' cell (export scale), climbs from the '<' floor up to the
  surface, one block up per block forward. Direction: the side of '<' with the most open floor (the
  first steps stand inside the room).
- Before any block is placed, a check (wait -> rules/check) verifies the dungeon fits:
  the bottom is above the world floor (export.world_min_y, default -64), and sample columns over
  the whole footprint are solid between the dungeon top and the surface (no air, water or lava:
  caves, lakes, valleys). On failure nothing is built and chat says why.
"""
from __future__ import annotations

from .base import Rule, RuleContext, entrance_size

DIRS = (("north", 0, -1), ("east", 1, 0), ("south", 0, 1), ("west", -1, 0))
STAIR = "minecraft:stone_brick_stairs"
SUPPORT = "minecraft:stone_bricks"
SAMPLE = 4
NOT_SOLID = ("minecraft:air", "minecraft:cave_air", "minecraft:water", "minecraft:lava")


def wants_underground(model, ctx: RuleContext) -> bool:
    mode = (ctx.options or {}).get("underground", "auto")
    if mode in (True, "true", "yes"):
        return True
    if mode in (False, "false", "no"):
        return False
    return "ground" not in model.roles.values()


class Underground(Rule):
    name = "underground"

    def transform(self, model, ctx: RuleContext) -> None:
        if not model.shell or not wants_underground(model, ctx):
            return
        cover = int((ctx.options or {}).get("cover", 2))
        top = max(y for _, y, _ in model.shell)
        shift = top + 1 + cover            # surface block is at y = -1
        moved = model.translated(0, 0, -shift)
        model.__dict__.update(moved.__dict__)
        model.notes["underground"] = {"shift": shift}
        self._stairs(model, floor=-1 - shift, width=entrance_size(model, (0, -shift, 0)))

    def _stairs(self, model, floor: int, width: int = 1) -> None:
        """Staircase as wide as the '<' cell (`width` = export scale), which spans 0..width-1 on X and Z."""
        roles, shell, doors = model.roles, model.shell, model.doors   # door cells keep role "air"
        steps = -1 - floor                 # last step replaces the surface block

        def cells(dx: int, dz: int, k: int):
            """The `width` blocks of step k (1 = next to the '<' cell), across the direction."""
            along = width - 1 + k if dx + dz > 0 else -k
            return [(along, i) if dx else (i, along) for i in range(width)]

        def open_run(dx: int, dz: int) -> int:
            n = 0
            while n < steps and all(roles.get((x, floor + 1, z)) == "air" and (x, floor + 1, z) not in doors
                                    for x, z in cells(dx, dz, n + 1)):
                n += 1
            return n

        name, dx, dz = max(DIRS, key=lambda d: open_run(d[1], d[2]))
        for k in range(1, steps + 1):
            y = floor + k
            for x, z in cells(dx, dz, k):
                for yy in range(floor + 1, y):       # solid under the step where the room is open
                    if roles.get((x, yy, z)) == "air" and (x, yy, z) not in doors:
                        shell[x, yy, z], roles[x, yy, z] = SUPPORT, "wall"
                shell[x, y, z], roles[x, y, z] = f"{STAIR}[facing={name},half=bottom]", "stair"
                for yy in range(y + 1, y + 4):       # headroom, up through ceiling and ground
                    shell[x, yy, z], roles[x, yy, z] = "minecraft:air", "air"
                for yy in range(y, y + 4):           # a door in the way would float in the stairwell
                    doors.pop((x, yy, z), None)
        model.notes["underground"]["stairs"] = name

    def on_check(self, ctx: RuleContext) -> list[str]:
        model = ctx.model
        if model is None or "underground" not in model.notes or not model.shell:
            return []
        fail = f"scoreboard players set {ctx.fail_holder} {ctx.namespace} 1"
        marker = f"@e[type=minecraft:marker,tag={ctx.namespace}.{ctx.ident},limit=1]"
        ymin = min(y for _, y, _ in model.shell)
        top = max(y for (x, y, z), r in model.roles.items() if r not in ("stair", "air"))
        world_min = int((ctx.options or {}).get("world_min_y", -64))
        y_score = f"#{ctx.ident}.y"
        holder = f"{ctx.fail_holder} {ctx.namespace}"
        lines = []
        cols = sorted({(x, z) for x, _, z in model.shell})
        xs = sorted({x for x, _ in cols})
        zs = sorted({z for _, z in cols})
        colset = set(cols)
        sample = [(x, z) for x in xs[::SAMPLE] + xs[-1:] for z in zs[::SAMPLE] + zs[-1:] if (x, z) in colset]
        stairs = {(x, z) for (x, _, z), r in model.roles.items() if r == "stair"}
        checks = []
        for x, z in dict.fromkeys(sample):
            if (x, z) in stairs:
                continue
            for y in range(top + 1, 0):
                for block in NOT_SOLID:
                    checks.append(f"execute if block ~{x} ~{y} ~{z} {block} run scoreboard players set {holder} 2")
        lines += checks
        lines += [  # world floor last: it overrides the surface reason
            f"execute store result score {y_score} {ctx.namespace} run data get entity {marker} Pos[1]",
            f"execute if score {y_score} {ctx.namespace} matches ..{world_min - ymin - 1} run {fail}",
            f"scoreboard players reset {y_score} {ctx.namespace}",
            f"execute if score {holder} matches 1 run tellraw @a "
            f'"{ctx.namespace}: {ctx.ident} does not fit underground: it would go below the world floor (y {world_min})"',
            f"execute if score {holder} matches 2 run tellraw @a "
            f'"{ctx.namespace}: {ctx.ident} does not fit underground: the ground above it has caves, water or air"',
        ]
        return lines
