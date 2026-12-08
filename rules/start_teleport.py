"""Start and end of the adventure.

Start: a pressure plate outside the dungeon empties the player's inventory and teleports them to '<'.
The plate sits on a command block, PAD_DISTANCE blocks ahead of the player (horizontal look
direction), between the player and the dungeon. Under it: an impulse block that clears the
inventory, then a chain block that teleports. Export option "start_clear_inventory": false keeps
the inventory. The destination is a marker entity at the centre of the entrance cell, so the
command blocks need no coordinates.

A lobby marker stays where the player stood when the build started, facing the plate.

End: with an `exit` marker (post-processing writes it on '>'), command blocks under the exit floor
show a victory title and the ending text, play a sound, and teleport the player back to the lobby,
in front of the start plate.

Reset removes the plate (ground blocks put back) and every marker. Rebuilding replaces them.
"""
from __future__ import annotations

import json

from .base import Rule, RuleContext, cell_blocks, command_block, entrance_size, floor_blocks

PAD_DISTANCE = 5
VICTORY_TITLE = "Victory!"
VICTORY_SUBTITLE = "You found the exit!"
VICTORY_SOUND = "minecraft:ui.toast.challenge_complete"


def _text(text: str, color: str | None = None) -> str:
    """A text component (JSON is valid SNBT)."""
    return json.dumps({"text": text, **({"color": color} if color else {})}, ensure_ascii=False)


def exit_marker(ctx: RuleContext) -> dict | None:
    return next((m for m in ctx.markers or [] if m.get("kind") == "exit"), None)


class StartTeleport(Rule):
    name = "start_teleport"

    def on_start(self, ctx: RuleContext) -> list[str]:
        dest = ctx.tag("dest")
        tp = f"tp @p @e[type=minecraft:marker,tag={dest},limit=1]"
        here = f"execute rotated ~ 0 positioned ^ ^ ^{PAD_DISTANCE} align xyz run"
        pad, lobby = ctx.tag("pad"), ctx.tag("lobby")
        if (ctx.options or {}).get("start_clear_inventory", True):
            blocks = [f'{here} setblock ~ ~-1 ~ minecraft:command_block[facing=down]{{Command:"clear @p"}}',
                      f'{here} setblock ~ ~-2 ~ minecraft:chain_command_block[facing=down]{{Command:"{tp}",auto:1b}}']
        else:
            blocks = [f'{here} setblock ~ ~-1 ~ minecraft:command_block{{Command:"{tp}"}}']
        return [
            *self.on_reset(ctx),
            *blocks,
            f"{here} setblock ~ ~ ~ minecraft:stone_pressure_plate",
            f'{here} summon minecraft:marker ~ ~ ~ {{Tags:["{ctx.namespace}","{pad}"]}}',
            f'summon minecraft:marker ~ ~ ~ {{Tags:["{ctx.namespace}","{lobby}"]}}',
            f"tp @e[type=minecraft:marker,tag={lobby},limit=1] ~ ~ ~ ~ 0",
        ]

    def on_reset(self, ctx: RuleContext) -> list[str]:
        pad = f"@e[type=minecraft:marker,tag={ctx.tag('pad')}]"
        below = ctx.ground[1] if len(ctx.ground) > 1 else ctx.ground[0]
        return [
            f"execute at {pad} run setblock ~ ~ ~ minecraft:air",
            f"execute at {pad} run setblock ~ ~-1 ~ {ctx.ground[0]}",
            f"execute at {pad} run setblock ~ ~-2 ~ {below}",
            f"kill {pad}",
            f"kill @e[type=minecraft:marker,tag={ctx.tag('dest')}]",
            f"kill @e[type=minecraft:marker,tag={ctx.tag('lobby')}]",
        ]

    def on_built(self, ctx: RuleContext) -> list[str]:
        x, y, z = ctx.anchor
        half = entrance_size(ctx.model, ctx.anchor) / 2   # centre of the '<' cell (2x2 with scale 2)
        return [f'summon minecraft:marker ~{x + half:g} ~{y or ""} ~{z + half:g} '
                f'{{Tags:["{ctx.namespace}","{ctx.tag("dest")}"]}}']

    def transform(self, model, ctx: RuleContext) -> None:
        m = exit_marker(ctx)
        if m is None:
            return
        s = int((ctx.options or {}).get("scale", 1))
        floors = floor_blocks(model, cell_blocks(model, m, s))
        if not floors:
            model.warnings.append(f"start_teleport: no floor at the exit ({m['x']}, {m['y']})")
            return
        fy = min(p[1] for p in floors)
        x0 = min(p[0] for p in floors if p[1] == fy)
        z0 = min(p[2] for p in floors if p[1] == fy and p[0] == x0)
        lobby = f"@e[type=minecraft:marker,tag={ctx.tag('lobby')},limit=1]"
        cmds = self.victory_commands(m, s, lobby)
        for i, cmd in enumerate(cmds):
            # a player standing on the exit cell: feet at fy + 1, i.e. i + 2 above block i
            cmd = cmd.replace("@a[V]", f"@a[dx={s - 1},dy=1,dz={s - 1}]").replace("~DY", f"~{i + 2}")
            p = (x0, fy - 1 - i, z0)
            model.shell.pop(p, None)
            model.roles.pop(p, None)
            kind = "repeating_command_block" if i == 0 else "chain_command_block"
            model.objects[p] = command_block(kind, "down", cmd, auto=True, conditional=i > 0)

    @staticmethod
    def victory_commands(m: dict, scale: int, lobby: str) -> list[str]:
        """Command chain, top to bottom. @a[V] = players on the exit cell; ~DY = up to their feet.
        Each block after the first runs only if the one above succeeded (a player is there)."""
        at = "execute align xyz positioned ~ ~DY ~"
        title = m.get("title") or VICTORY_TITLE
        subtitle = m.get("subtitle") or VICTORY_SUBTITLE
        cmds = [
            f"{at} if entity {lobby} run title @a[V] subtitle {_text(subtitle, 'yellow')}",
            f"{at} run title @a[V] title {_text(title, 'gold')}",
        ]
        if m.get("lines"):
            cmds.append(f"{at} run tellraw @a[V] {_text(chr(10).join(m['lines']), 'gold')}")
        cmds += [
            f"{at} as @a[V] at @s run playsound {VICTORY_SOUND} master @s",
            f"{at} as @a[V] run tp @s {lobby}",
        ]
        return cmds
