"""Rule interface. Rules restyle the voxel model and/or return command lines.
They never touch files or the map grid."""
from __future__ import annotations

from dataclasses import dataclass, field

from mccommon.text import snbt_cmd

FLOOR_ROLES = ("floor", "ground", "mark")   # model roles a player stands on

@dataclass(frozen=True)
class RuleContext:
    ident: str                      # dungeon id: functions are <namespace>:<ident>
    namespace: str                  # datapack namespace, "mcgen"
    anchor: tuple[int, int, int]    # anchor cell (export.anchor, default the entrance '<'), feet level, relative to the origin marker
    markers: list[dict] = field(default_factory=list)  # sidecar JSON markers, map cell coords
    ground: list[str] = field(default_factory=lambda: [  # terrain from feet-1 down (as export.ground)
        "minecraft:grass_block", "minecraft:dirt", "minecraft:dirt", "minecraft:bedrock"])
    seed: int = 0                   # map seed (sidecar JSON, else from the file name)
    generator: str = ""             # generator name, e.g. "basic", "chaotic_city"
    options: dict = field(default_factory=dict)  # the export section of config.json
    model: object = None            # the voxel model as built, coords relative to the origin (command hooks)

    @property
    def fail_holder(self) -> str:
        """Score holder a check sets to >= 1 to stop the build (objective = namespace)."""
        return f"#{self.ident}.fail"

    def tag(self, name: str) -> str:
        """Entity tag owned by this dungeon, e.g. mcgen.dest.<ident>."""
        return f"{self.namespace}.{name}.{self.ident}"


class Rule:
    name = ""

    def transform(self, model, ctx: RuleContext) -> None:
        """Change the voxel model in place before commands are made (e.g. restyle blocks).
        `model.roles` says what each shell voxel is. Coordinates are anchor-relative."""

    def on_start(self, ctx: RuleContext) -> list[str]:
        """Runs as the player, at the player, when the build starts (before any block)."""
        return []

    def on_check(self, ctx: RuleContext) -> list[str]:
        """Runs at the origin marker once the chunks are loaded, before any block. Set
        ctx.fail_holder to 1 or more (and say why in chat) to stop the build."""
        return []

    def on_reset(self, ctx: RuleContext) -> list[str]:
        """Runs with no position when the dungeon is reset. Find your things by entity tag."""
        return []

    def on_built(self, ctx: RuleContext) -> list[str]:
        """Runs at the origin marker after the build. Relative coords (~) are dungeon coords."""
        return []

    def functions(self, ctx: RuleContext) -> dict[str, list[str]]:
        """Extra functions, name -> lines. Written as <namespace>:<dungeon>/rules/<rule name>/<name>,
        so hooks and command blocks can call them (see function_name). Names: lowercase a-z, 0-9,
        _ . - and / for folders."""
        return {}


def function_name(ctx: RuleContext, rule: str, name: str) -> str:
    """Full name of an extra function of a rule, e.g. mcgen:dun/rules/puzzles/p0/tick."""
    return f"{ctx.namespace}:{ctx.ident}/rules/{rule}/{name}"


def entrance_size(model, anchor: tuple[int, int, int]) -> int:
    """Width in blocks of the '<' cell whose min corner is at `anchor` (feet level): the export
    `scale`. Read from the model, so rules need not know the option."""
    if model is None:
        return 1
    x, y, z = anchor
    n = 1
    while model.roles.get((x + n, y - 1, z)) == "mark":
        n += 1
    return n


def cell_blocks(model, marker: dict, scale: int) -> list[tuple[int, int]]:
    """Block columns (x, z) of the map cell of `marker` ({x, y} in map cells), row by row
    (north to south, west to east): the first one is the cell's north-west corner."""
    ax, az = model.anchor
    x0, z0 = int(marker["x"]) * scale - ax, int(marker["y"]) * scale - az
    return [(x0 + dx, z0 + dz) for dz in range(scale) for dx in range(scale)]


def floor_blocks(model, cells, index: dict | None = None) -> list[tuple[int, int, int]]:
    """Floor blocks (roles FLOOR_ROLES) in the block columns `cells`, sorted.
    `index`: a floor_index of the model, for a rule that asks many times while its floors stay put
    (one scan of the model instead of one per call)."""
    if index is not None:
        return sorted(p for c in set(cells) for p in index.get(c, ()))
    cells = set(cells)
    return sorted(p for p, r in model.roles.items() if (p[0], p[2]) in cells and r in FLOOR_ROLES)


def floor_index(model) -> dict[tuple[int, int], list[tuple[int, int, int]]]:
    """Floor blocks by block column (x, z), for floor_blocks(..., index=). A snapshot: build it
    again after changing floor roles."""
    index: dict[tuple[int, int], list[tuple[int, int, int]]] = {}
    for p, r in model.roles.items():
        if r in FLOOR_ROLES:
            index.setdefault((p[0], p[2]), []).append(p)
    return index


def command_block(kind: str, facing: str, cmd: str, auto: bool = False, conditional: bool = False) -> str:
    """A command block state + NBT. kind: command_block, chain_command_block, repeating_command_block."""
    cond = ",conditional=true" if conditional else ""
    return (f"minecraft:{kind}[facing={facing}{cond}]"
            f"{{Command:{snbt_cmd(cmd)},{'auto:1b,' if auto else ''}TrackOutput:0b}}")
