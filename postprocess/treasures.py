"""Custom treasures: named containers with a fixed content, placed by post-processing.

A treasure is data: container block, name (per language) and stacks. The `objects` rule builds it
from a `chest` marker with `container` and `name`.

    marker = treasure_marker("materials_box", "en", x, y, wall)
"""
from __future__ import annotations

TREASURES: dict[str, dict] = {
    # basic materials to make a first set of tools and weapons: smelt the raw iron in the forge furnace
    "materials_box": {
        "container": "barrel",
        "name": {"en": "Materials box", "it": "Cassa dei materiali"},
        "items": [
            {"item": "minecraft:raw_iron", "count": 6},
            {"item": "minecraft:cobblestone", "count": 16},
            {"item": "minecraft:oak_planks", "count": 16},
            {"item": "minecraft:stick", "count": 8},
            {"item": "minecraft:string", "count": 4},
        ],
    },
}


def treasure_name(key: str, language: str = "en") -> str:
    names = TREASURES[key]["name"]
    return names.get(language, names["en"])


def treasure_marker(key: str, language: str, x: int, y: int, wall: str) -> dict:
    t = TREASURES[key]
    return {"kind": "chest", "id": key, "source": f"treasure.{key}", "x": x, "y": y, "wall": wall,
            "container": t["container"], "name": treasure_name(key, language),
            "items": [dict(s) for s in t["items"]]}
