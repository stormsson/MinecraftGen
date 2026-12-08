# Rule: start_teleport

[↑ Rules](index.md)

Start of the adventure. Maps are sealed (`<` is a staircase inside, not a gap in the wall), so the player enters by teleport.

- `on_start`: a stone pressure plate on a command block, 5 blocks straight ahead of the player (horizontal look direction), so between the player and the dungeon (built 10 blocks ahead).
- `on_built`: a marker entity on the entrance cell, tag `mcgen.dest.<id>`.
- The command block runs `tp @p @e[type=minecraft:marker,tag=mcgen.dest.<id>,limit=1]`: no coordinates, so it works wherever the dungeon is.
- A pad marker sits on the plate. `on_reset` removes plate and command block (ground block back) and both markers. Rebuilding does the same before placing a new plate.

Needs command blocks: fine in single player / LAN with cheats; a dedicated server needs `enable-command-block=true`.
