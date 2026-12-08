"""Map glyphs. Single source of truth: docs/architecture/decisions/0002-map-format-ascii.md"""

WALL = "#"
FLOOR = "."
DOOR = "+"
UP = "<"      # entrance / stairs up
DOWN = ">"    # exit / stairs down
VOID = " "    # solid rock or nothing: the reader places no blocks

GLYPHS = {WALL, FLOOR, DOOR, UP, DOWN, VOID}
PASSABLE = {FLOOR, DOOR, UP, DOWN}
