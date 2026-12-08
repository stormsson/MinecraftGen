"""Generator registry. Each entry has generate(width, height, rng, **params) -> Grid and MIN_AREA_PCT."""
from types import SimpleNamespace

from . import basic, cave_pools, cellular, city, delve, maze, roguey, spotty

GENERATORS = {
    "spotty": spotty,
    "roguey": roguey,
    "basic": basic,
    "maze": maze,
    "delve": delve,
    "cellular": cellular,
    "cave_pools": cave_pools,
    "chaotic_city": SimpleNamespace(generate=city.chaotic_city, MIN_AREA_PCT=city.MIN_AREA_PCT),
    "stronghold": SimpleNamespace(generate=city.stronghold, MIN_AREA_PCT=city.MIN_AREA_PCT),
}
