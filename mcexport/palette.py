"""Glyph -> block mapping. Every glyph has a `kind` that says how its column is built.

Kinds:
  void     nothing is placed (terrain stays)
  wall     solid column from below the floor up to the ceiling row
  floor    floor block, air above, optional ceiling (null = open sky)
  door     floor, door (2 blocks), lintel up to the ceiling row
  liquid   bed, liquid `depth` blocks down from floor level, air, ceiling
  feature  floor block, air, then `place feature` (trees) after the shell; optional `stilts`:
           that many `stilt_block` under the feature (taller trunk)
  object   floor block (can be a spawner), optional `block` on it (chest, altar),
           optional `summon` entity on it (boss). Markers C M B A F.

`ceiling: "auto"` (floor, liquid, feature) copies the nearest cell with a fixed ceiling, so a pool in
a cave gets a roof and a river in a city gets open sky.
"""
from __future__ import annotations

import copy

KINDS = {"void", "wall", "floor", "door", "liquid", "feature", "object"}

_WALL = "minecraft:stone_bricks"
_FLOOR = "minecraft:polished_andesite"

DEFAULT_PALETTE: dict = {
    # air blocks between floor and ceiling (player is 2 tall)
    "interior_height": 3,
    # block under floors, liquids and walls
    "foundation": "minecraft:stone",
    # ceiling lights, at most `spacing` cells apart. null disables.
    "light": {"block": "minecraft:glowstone", "spacing": 6},
    # invisible light blocks (minecraft:light) at head height under a ceiling, at most `spacing`
    # blocks apart: rooms bright enough to see in. Spacing 1 (every floor column) gives light 14 at
    # the feet; spacing 4 left most floor at 11-13, which Minecraft draws at half the brightness
    # of 15 or less, so the dungeon looked dark. A full layer is also the fewest fill commands.
    # null disables.
    "fill_light": {"level": 15, "spacing": 1},
    # glyph used for glyphs not listed below (content markers A-Z). null = error.
    "unknown": ".",
    "glyphs": {
        "#": {"kind": "wall", "block": _WALL},
        ".": {"kind": "floor", "floor": _FLOOR, "ceiling": _WALL},
        ",": {"kind": "floor", "floor": "minecraft:cobblestone", "ceiling": None},
        "<": {"kind": "floor", "floor": "minecraft:emerald_block", "ceiling": "auto"},
        ">": {"kind": "floor", "floor": "minecraft:gold_block", "ceiling": "auto"},
        "^": {"kind": "floor", "floor": _FLOOR, "ceiling": "auto"},  # trap cell: plain floor; the traps rule builds the trap
        "+": {"kind": "door", "floor": _FLOOR, "door": "minecraft:oak_door", "lintel": _WALL},
        "~": {"kind": "liquid", "liquid": "minecraft:water", "depth": 1, "bed": "minecraft:clay", "ceiling": "auto"},
        "w": {"kind": "liquid", "liquid": "minecraft:water", "depth": 3, "bed": "minecraft:clay", "ceiling": "auto"},
        "l": {"kind": "liquid", "liquid": "minecraft:lava", "depth": 2, "bed": "minecraft:blackstone", "ceiling": "auto"},
        # vanilla oak on a 3-log stilt: no leaves in the lowest blocks, so the player walks under
        "t": {"kind": "feature", "floor": "minecraft:grass_block", "feature": "minecraft:oak", "ceiling": "auto",
              "stilts": 3, "stilt_block": "minecraft:oak_log"},
        " ": {"kind": "void"},
        # markers (step 8 prefabs), meaning fixed by ADR 0002
        "C": {"kind": "object", "floor": _FLOOR, "ceiling": "auto",
              "block": 'minecraft:chest[facing=south]{LootTable:"minecraft:chests/simple_dungeon"}'},
        "M": {"kind": "object", "ceiling": "auto",
              "floor": 'minecraft:spawner{SpawnData:{entity:{id:"minecraft:zombie"}}}'},
        "B": {"kind": "object", "floor": "minecraft:crying_obsidian", "ceiling": "auto",
              "summon": "minecraft:vindicator{PersistenceRequired:1b}"},
        "A": {"kind": "object", "floor": "minecraft:chiseled_stone_bricks", "ceiling": "auto",
              "block": "minecraft:enchanting_table"},
        "F": {"kind": "object", "floor": _FLOOR, "ceiling": "auto", "block": "minecraft:water_cauldron[level=3]"},
    },
}

_REQUIRED = {
    "void": (),
    "wall": ("block",),
    "floor": ("floor",),
    "door": ("floor", "door", "lintel"),
    "liquid": ("liquid", "depth", "bed"),
    "feature": ("floor", "feature"),
    "object": ("floor",),
}


def merge_palette(override: dict | None) -> dict:
    """Default palette with `override` on top. Glyph entries are replaced whole, not merged."""
    pal = copy.deepcopy(DEFAULT_PALETTE)
    for key, value in (override or {}).items():
        if key == "glyphs":
            pal["glyphs"].update(copy.deepcopy(value))
        else:
            pal[key] = copy.deepcopy(value)
    validate(pal)
    return pal


def validate(pal: dict) -> None:
    if not isinstance(pal.get("interior_height"), int) or pal["interior_height"] < 2:
        raise ValueError("palette: interior_height must be an int >= 2")
    light = pal.get("light")
    if light is not None and (not light.get("block") or int(light.get("spacing", 0)) < 1):
        raise ValueError("palette: light needs block and spacing >= 1, or null")
    fill = pal.get("fill_light")
    if fill is not None and (int(fill.get("spacing", 0)) < 1 or not 1 <= int(fill.get("level", 15)) <= 15):
        raise ValueError("palette: fill_light needs spacing >= 1 and level 1-15, or null")
    for glyph, spec in pal["glyphs"].items():
        if len(glyph) != 1:
            raise ValueError(f"palette: glyph {glyph!r} must be one character")
        kind = spec.get("kind")
        if kind not in KINDS:
            raise ValueError(f"palette: glyph {glyph!r} has unknown kind {kind!r}")
        for field in _REQUIRED[kind]:
            if spec.get(field) in (None, ""):
                raise ValueError(f"palette: glyph {glyph!r} ({kind}) needs {field!r}")
        if kind == "liquid" and int(spec["depth"]) < 1:
            raise ValueError(f"palette: glyph {glyph!r} depth must be >= 1")
    unknown = pal.get("unknown")
    if unknown is not None and unknown not in pal["glyphs"]:
        raise ValueError(f"palette: unknown={unknown!r} is not a glyph")


def spec_for(pal: dict, glyph: str) -> dict:
    spec = pal["glyphs"].get(glyph)
    if spec is None:
        if pal.get("unknown") is None:
            raise ValueError(f"no palette entry for glyph {glyph!r}")
        spec = pal["glyphs"][pal["unknown"]]
    return spec


def foundation_depth(pal: dict) -> int:
    depths = [int(s["depth"]) for s in pal["glyphs"].values() if s["kind"] == "liquid"]
    return max([1, *depths])
