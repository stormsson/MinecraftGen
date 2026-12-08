"""Theme names: which material theme a map gets, from its generator or export.theme.

The block mixes of each theme live in rules/materials.py (THEMES); this module only knows the
names, so post-processing (decoration rulesets) can pick a theme without importing rules.
"""
from __future__ import annotations

THEME_NAMES = ("dungeon", "cave", "fortress", "nature")

GENERATOR_THEME = {
    "basic": "dungeon", "roguey": "dungeon", "maze": "dungeon", "delve": "dungeon", "spotty": "dungeon",
    "cellular": "cave", "cave_pools": "cave", "noise_cave": "cave",
    "chaotic_city": "fortress", "stronghold": "fortress", "fortress": "fortress",
    "forest": "nature", "swamp": "nature",
}


def theme_name(generator: str, override: str | None = "auto") -> str:
    """Theme of a map: `override` (export.theme) unless "auto" or empty, else from the generator name."""
    theme = override or "auto"
    if theme != "auto":
        if theme not in THEME_NAMES:
            raise ValueError(f"unknown theme {theme!r} (known: {', '.join(sorted(THEME_NAMES))})")
        return theme
    for gen in sorted(GENERATOR_THEME, key=len, reverse=True):
        if generator.startswith(gen):
            return GENERATOR_THEME[gen]
    return "dungeon"
