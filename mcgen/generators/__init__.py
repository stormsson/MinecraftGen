"""Generator registry. Each module: generate(width, height, rng, **params) -> Grid, and MIN_AREA_PCT."""
from . import basic, cellular, delve, maze, roguey, spotty

GENERATORS = {
    "spotty": spotty,
    "roguey": roguey,
    "basic": basic,
    "maze": maze,
    "delve": delve,
    "cellular": cellular,
}
