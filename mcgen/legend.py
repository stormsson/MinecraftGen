"""Map glyphs. Single source of truth: docs/architecture/decisions/0002-map-format-ascii.md"""

WALL = "#"
FLOOR = "."
DOOR = "+"
UP = "<"      # entrance / stairs up
DOWN = ">"    # exit / stairs down
VOID = " "    # solid rock or nothing: the reader places no blocks
OUTDOOR = ","  # floor with open sky (no ceiling): streets, courtyards
SHALLOW = "~"  # shallow water, 1 block deep: walkable
DEEP = "w"     # deep water: swimmable, not counted as a path
LAVA = "l"     # lava: never a path
TREE = "t"     # tree (or mangrove): blocks movement

GLYPHS = {WALL, FLOOR, DOOR, UP, DOWN, VOID, OUTDOOR, SHALLOW, DEEP, LAVA, TREE}
PASSABLE = {FLOOR, DOOR, UP, DOWN, OUTDOOR, SHALLOW}
LIQUID = {SHALLOW, DEEP, LAVA}
SOLID = {WALL, VOID}
