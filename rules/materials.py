"""Wall materials: varied but consistent blocks, by theme.

Requirement (docs/rules/materials.md):
- One theme per map, chosen from the generator (dungeon, cave, fortress, nature), overridable
  with export.theme in config.json.
- Each role (wall, floor, ground, ceiling) is a weighted mix of a few related blocks of the theme,
  so surfaces look worn but stay one style.
- Accents: the wall course right above the floor ("base") and exposed wall corners ("corner")
  get a fixed block where the theme defines one.
- Deterministic: the block is a hash of (map seed, position). Same map + seed = same dungeon.
- Untouched: lights, entrance/exit and marker floors, foundations, liquids, doors, objects.
"""
from __future__ import annotations

import zlib

from mccommon.grid import N4

from .base import FLOOR_ROLES, Rule, RuleContext

Mix = list[tuple[str, int]]

THEMES: dict[str, dict[str, Mix]] = {
    "dungeon": {
        "wall": [("minecraft:stone_bricks", 70), ("minecraft:mossy_stone_bricks", 15), ("minecraft:cracked_stone_bricks", 15)],
        "base": [("minecraft:polished_andesite", 1)],
        "corner": [("minecraft:chiseled_stone_bricks", 1)],
        "floor": [("minecraft:polished_andesite", 60), ("minecraft:andesite", 25), ("minecraft:cobblestone", 15)],
        "ceiling": [("minecraft:stone_bricks", 80), ("minecraft:cracked_stone_bricks", 20)],
        "ground": [("minecraft:cobblestone", 70), ("minecraft:mossy_cobblestone", 30)],
    },
    "cave": {
        "wall": [("minecraft:stone", 50), ("minecraft:andesite", 20), ("minecraft:tuff", 15), ("minecraft:cobblestone", 15)],
        "floor": [("minecraft:stone", 50), ("minecraft:andesite", 25), ("minecraft:coarse_dirt", 15), ("minecraft:cobblestone", 10)],
        "ceiling": [("minecraft:stone", 60), ("minecraft:andesite", 20), ("minecraft:tuff", 20)],
        "ground": [("minecraft:stone", 50), ("minecraft:coarse_dirt", 30), ("minecraft:moss_block", 20)],
    },
    "fortress": {
        "wall": [("minecraft:deepslate_bricks", 60), ("minecraft:cracked_deepslate_bricks", 20), ("minecraft:deepslate_tiles", 20)],
        "base": [("minecraft:polished_deepslate", 1)],
        "corner": [("minecraft:chiseled_deepslate", 1)],
        "floor": [("minecraft:spruce_planks", 80), ("minecraft:dark_oak_planks", 20)],
        "ceiling": [("minecraft:dark_oak_planks", 1)],
        "ground": [("minecraft:cobblestone", 50), ("minecraft:stone_bricks", 30), ("minecraft:mossy_cobblestone", 20)],
    },
    "nature": {
        "wall": [("minecraft:mossy_cobblestone", 60), ("minecraft:cobblestone", 25), ("minecraft:mossy_stone_bricks", 15)],
        "floor": [("minecraft:polished_andesite", 60), ("minecraft:andesite", 25), ("minecraft:cobblestone", 15)],
        "ceiling": [("minecraft:mossy_stone_bricks", 1)],
        "ground": [("minecraft:grass_block", 75), ("minecraft:moss_block", 10), ("minecraft:podzol", 10), ("minecraft:coarse_dirt", 5)],
    },
}

GENERATOR_THEME = {
    "basic": "dungeon", "roguey": "dungeon", "maze": "dungeon", "delve": "dungeon", "spotty": "dungeon",
    "cellular": "cave", "cave_pools": "cave", "noise_cave": "cave",
    "chaotic_city": "fortress", "stronghold": "fortress", "fortress": "fortress",
    "forest": "nature", "swamp": "nature",
}

ROLES = ("wall", "floor", "ceiling", "ground")


def theme_name(generator: str, override: str | None = "auto") -> str:
    """Theme of a map: `override` (export.theme) unless "auto" or empty, else from the generator name."""
    theme = override or "auto"
    if theme != "auto":
        if theme not in THEMES:
            raise ValueError(f"unknown theme {theme!r} (known: {', '.join(sorted(THEMES))})")
        return theme
    for gen in sorted(GENERATOR_THEME, key=len, reverse=True):
        if generator.startswith(gen):
            return GENERATOR_THEME[gen]
    return "dungeon"


def theme_for(ctx: RuleContext) -> str:
    return theme_name(ctx.generator, (ctx.options or {}).get("theme"))


def pick(mix: Mix, seed: int, pos: tuple[int, int, int], salt: str = "") -> str:
    total = sum(w for _, w in mix)
    r = zlib.crc32(f"{seed}:{salt}:{pos[0]}:{pos[1]}:{pos[2]}".encode()) % total
    for block, w in mix:
        if r < w:
            return block
        r -= w
    return mix[-1][0]


def _visible(roles: dict, pos: tuple[int, int, int]) -> bool:
    x, y, z = pos
    for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
        if roles.get((x + d[0], y + d[1], z + d[2]), "air") == "air":
            return True
    return False


class Materials(Rule):
    name = "materials"

    def transform(self, model, ctx: RuleContext) -> None:
        theme = THEMES[theme_for(ctx)]
        roles = model.roles
        corners = _corners(roles) if "corner" in theme else set()
        for pos, role in roles.items():
            if role not in ROLES or role not in theme:
                continue
            x, y, z = pos
            block = None
            if role == "wall":
                exposed = [(x + dx, y, z + dz) for dx, dz in N4 if roles.get((x + dx, y, z + dz)) == "air"]
                on_floor = any(roles.get((ex, y - 1, ez)) in FLOOR_ROLES for ex, _, ez in exposed)
                if on_floor and "base" in theme:
                    block = theme["base"][0][0]
                elif pos in corners:
                    block = theme["corner"][0][0]
                elif not _visible(roles, pos):
                    block = theme["wall"][0][0]  # hidden inside the wall: the main block merges into big fills
            if block is None:
                block = pick(theme[role], ctx.seed, pos, role)
            model.shell[pos] = block


def _corners(roles: dict) -> set[tuple[int, int, int]]:
    """Visible wall blocks where a wall turns: outer corners (air on two sides) and both
    blocks flanking an inner corner (wall on two sides, air on the diagonal)."""
    out = set()
    for (x, y, z), role in roles.items():
        if role != "wall":
            continue
        air = {(dx, dz) for dx, dz in N4 if roles.get((x + dx, y, z + dz)) == "air"}
        if any((dx, 0) in air for dx in (1, -1)) and any((0, dz) in air for dz in (1, -1)):
            out.add((x, y, z))
            continue
        for dx in (1, -1):
            for dz in (1, -1):
                if (roles.get((x + dx, y, z)) == "wall" and roles.get((x, y, z + dz)) == "wall"
                        and roles.get((x + dx, y, z + dz)) == "air"):
                    out.update({(x + dx, y, z), (x, y, z + dz)})
    return out
