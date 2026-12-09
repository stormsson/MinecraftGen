"""Custom treasures: named containers with a fixed content, placed by post-processing.

A treasure is data: container block, name (per language) and stacks. The `objects` rule builds it
from a `chest` marker with `container` and `name`.

    marker = treasure_marker("materials_box", "en", x, y, wall)
"""
from __future__ import annotations

from mccommon.text import mc_id

from .start_room import kit_stacks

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


def special_stack(e: dict) -> dict:
    """A `special_item` entry as a chest stack: its item with a shown name, lore lines and,
    with `glint`, the enchantment shine."""
    comps: dict = {"minecraft:item_name": e["name"]}
    if e.get("lore"):
        comps["minecraft:lore"] = [{"text": line, "color": "gray", "italic": False} for line in e["lore"]]
    if e.get("glint"):
        comps["minecraft:enchantment_glint_override"] = True
    return {"item": mc_id(e["item"]), "count": 1, "components": comps}


def drop_stacks(drops: list, content: list[dict]) -> list[dict]:
    """A boss's `drops` (special_item ids, or description stacks) as chest stacks."""
    by_id = {e["id"]: e for e in content}
    out: list[dict] = []
    for d in drops:
        if isinstance(d, str):
            out.append(special_stack(by_id[d]))
        else:
            out += kit_stacks(d)
    return out
