"""Start of the adventure: a pressure plate outside the dungeon teleports the player to '<'.

Reset removes the plate (ground block put back) and both markers.
The plate sits on a command block, PAD_DISTANCE blocks ahead of the player (horizontal look
direction), between the player and the dungeon. The destination is a marker entity at the centre of
the entrance cell, so the command block needs no coordinates. Rebuilding replaces both.
"""
from __future__ import annotations

from .base import Rule, RuleContext, entrance_size

PAD_DISTANCE = 5


class StartTeleport(Rule):
    name = "start_teleport"

    def on_start(self, ctx: RuleContext) -> list[str]:
        dest = ctx.tag("dest")
        tp = f"tp @p @e[type=minecraft:marker,tag={dest},limit=1]"
        here = f"execute rotated ~ 0 positioned ^ ^ ^{PAD_DISTANCE} align xyz run"
        pad = ctx.tag("pad")
        return [
            *self.on_reset(ctx),
            f'{here} setblock ~ ~-1 ~ minecraft:command_block{{Command:"{tp}"}}',
            f"{here} setblock ~ ~ ~ minecraft:stone_pressure_plate",
            f'{here} summon minecraft:marker ~ ~ ~ {{Tags:["{ctx.namespace}","{pad}"]}}',
        ]

    def on_reset(self, ctx: RuleContext) -> list[str]:
        pad = f"@e[type=minecraft:marker,tag={ctx.tag('pad')}]"
        return [
            f"execute at {pad} run setblock ~ ~ ~ minecraft:air",
            f"execute at {pad} run setblock ~ ~-1 ~ {ctx.ground[0]}",
            f"kill {pad}",
            f"kill @e[type=minecraft:marker,tag={ctx.tag('dest')}]",
        ]

    def on_built(self, ctx: RuleContext) -> list[str]:
        x, y, z = ctx.anchor
        half = entrance_size(ctx.model, ctx.anchor) / 2   # centre of the '<' cell (2x2 with scale 2)
        return [f'summon minecraft:marker ~{x + half:g} ~{y or ""} ~{z + half:g} '
                f'{{Tags:["{ctx.namespace}","{ctx.tag("dest")}"]}}']
