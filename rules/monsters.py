"""Rule monsters (tool `monster`): mobs from `monster` markers, and no endless spawners.

Markers (sidecar JSON, map cell coords), written by post-processing:
  {"kind": "monster", "x": 30, "y": 22, "mob": "minecraft:spider", "count": 2, "name": "Bone guard"}

Build:
- every `M` anchor (marker with glyph "M") loses its zombie spawner: the floor block becomes the
  floor of a neighbouring cell. Export option "monsters_keep_spawners": true keeps them;
- each marker with a `mob` summons `count` mobs on its cell (spread over the cell's blocks):
  persistent, tagged mcgen.mob.<dungeon>, optional visible name. Fixed count: nothing respawns.
  Archers and fighters get their weapon (WEAPON): /summon with NBT gives them none.
Reset (and rebuild) kills the tagged mobs.
"""
from __future__ import annotations

from mccommon.text import mc_id, snbt_str

from .base import Rule, RuleContext, cell_blocks, floor_blocks

MAX_COUNT = 5
FALLBACK_FLOOR = "minecraft:stone_bricks"

TOOL = {
    "name": "monster",
    "rule": "monsters",
    "params": {"mob": "Minecraft entity id", "count": [1, MAX_COUNT], "name": "text, optional"},
    "markers": {"monster": "walkable floor cell: {kind: monster, x, y, mob, count, name?}"},
    "constraints": ["not near '<' (post-processing safe_radius)", "fixed count, no spawners"],
}

# per mob: extra NBT so it suits a kid's dungeon
EXTRA = {
    "minecraft:slime": "Size:1",
    "minecraft:zombie": "IsBaby:0b",
    "minecraft:husk": "IsBaby:0b",
    "minecraft:drowned": "IsBaby:0b",
}

# /summon with NBT skips the spawn setup that gives a mob its weapon: a skeleton gets no bow and
# cannot shoot. So the weapon is set here (1.21.5+ `equipment`), and it never drops.
WEAPON = {
    "minecraft:skeleton": "minecraft:bow",
    "minecraft:stray": "minecraft:bow",
    "minecraft:bogged": "minecraft:bow",
    "minecraft:pillager": "minecraft:crossbow",
    "minecraft:vindicator": "minecraft:iron_axe",
}


def weapon_nbt(mob: str) -> str | None:
    item = WEAPON.get(mob)
    if not item:
        return None
    return f'equipment:{{mainhand:{{id:"{item}",count:1}}}},drop_chances:{{mainhand:0.0f}}'


class Monsters(Rule):
    name = "monsters"

    def transform(self, model, ctx: RuleContext) -> None:
        opt = ctx.options or {}
        s = int(opt.get("scale", 1))
        markers = ctx.markers or []
        if not opt.get("monsters_keep_spawners"):
            for m in markers:
                if m.get("glyph") == "M":
                    self._unspawner(model, set(cell_blocks(model, m, s)))
        tag = ctx.tag("mob")
        for m in markers:
            if m.get("kind") != "monster" or not m.get("mob"):
                continue
            count = max(0, min(int(m.get("count", 1)), MAX_COUNT))
            floors = floor_blocks(model, cell_blocks(model, m, s))
            if not floors:
                model.warnings.append(f"monsters: no floor at ({m['x']}, {m['y']})")
                continue
            mob = mc_id(m["mob"])
            nbt = [f'PersistenceRequired:1b,Tags:["{ctx.namespace}","{tag}"]']
            if m.get("name"):
                nbt.append(f"CustomName:{snbt_str(m['name'])},CustomNameVisible:1b")
            if mob in EXTRA:
                nbt.append(EXTRA[mob])
            if weapon_nbt(mob):
                nbt.append(weapon_nbt(mob))
            for i in range(count):
                x, fy, z = floors[i % len(floors)]
                model.summons.append(((x, fy + 1, z), f"{mob}{{{','.join(nbt)}}}"))

    @staticmethod
    def _unspawner(model, cells: set) -> None:
        for p, block in list(model.shell.items()):
            if (p[0], p[2]) not in cells or "spawner" not in block:
                continue
            x, y, z = p
            floor = next((model.shell[n] for n in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1))
                          if model.roles.get(n) in ("floor", "ground") and "spawner" not in model.shell.get(n, "")),
                         FALLBACK_FLOOR)
            model.shell[p] = floor

    def on_start(self, ctx: RuleContext) -> list[str]:
        return self.on_reset(ctx)       # rebuild: remove the mobs of the last build

    def on_reset(self, ctx: RuleContext) -> list[str]:
        return [f"kill @e[tag={ctx.tag('mob')}]"]
