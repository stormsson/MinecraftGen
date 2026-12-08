"""Generator registry. Each entry has generate(width, height, rng, **params) -> Grid and MIN_AREA_PCT."""
from types import SimpleNamespace

from . import basic, cave_pools, cellular, city, delve, maze, natural, roguey, spotty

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
    "noise_cave": SimpleNamespace(generate=natural.noise_cave, MIN_AREA_PCT=natural.NOISE_CAVE_MIN_AREA),
    "forest": SimpleNamespace(generate=natural.forest, MIN_AREA_PCT=natural.FOREST_MIN_AREA),
    "swamp": SimpleNamespace(generate=natural.swamp, MIN_AREA_PCT=natural.SWAMP_MIN_AREA),
}
