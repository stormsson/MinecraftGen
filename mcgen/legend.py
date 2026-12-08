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


# Markers: walkable floor with content on it, placed by prefabs (step 8).
# The reader decides the Minecraft blocks/entities; the JSON sidecar lists them too.
CHEST = "C"     # treasure chest
MOB = "M"       # monster spawn
BOSS = "B"      # boss spawn
ALTAR = "A"     # altar / shrine
FOUNTAIN = "F"  # fountain
MARKERS = {CHEST: "chest", MOB: "mob", BOSS: "boss", ALTAR: "altar", FOUNTAIN: "fountain"}

GLYPHS = {WALL, FLOOR, DOOR, UP, DOWN, VOID, OUTDOOR, SHALLOW, DEEP, LAVA, TREE} | set(MARKERS)
PASSABLE = {FLOOR, DOOR, UP, DOWN, OUTDOOR, SHALLOW} | set(MARKERS)
LIQUID = {SHALLOW, DEEP, LAVA}
SOLID = {WALL, VOID}
