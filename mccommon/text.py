"""Text helpers for Minecraft ids and SNBT."""
from __future__ import annotations


def mc_id(name: str) -> str:
    """Namespaced id: "zombie" -> "minecraft:zombie"; ids with a namespace stay."""
    return name if ":" in name else f"minecraft:{name}"


def snbt_str(text) -> str:
    """A double-quoted SNBT string (backslashes, quotes and newlines escaped)."""
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def snbt_cmd(text: str) -> str:
    """A command as a single-quoted SNBT string (command block `Command`)."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"
