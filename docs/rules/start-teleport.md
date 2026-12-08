# Rule: start_teleport

[↑ Rules](index.md)

Start and end of the adventure. Maps are sealed (`<` is a staircase inside, not a gap in the wall), so the player enters by teleport.

## Start

- `on_start`: a stone pressure plate, 5 blocks straight ahead of the player (horizontal look direction), so between the player and the dungeon (built 10 blocks ahead).
- Under the plate: an impulse command block `clear @p` (the inventory is emptied: everyone starts with the kit only), then a chain block `tp @p @e[type=minecraft:marker,tag=mcgen.dest.<id>,limit=1]`. No coordinates, so it works wherever the dungeon is. Export option `"start_clear_inventory": false` keeps the inventory (one command block, as before).
- `on_start` also leaves a **lobby** marker (tag `mcgen.lobby.<id>`) where the player stands, facing the plate.
- `on_built`: a marker entity on the entrance cell, tag `mcgen.dest.<id>`.

## End: victory at the exit

Needs an `exit` marker, which post-processing writes on `>` ([special rooms](../post-processing/special-rooms.md#exit-victory)):

```json
{"kind": "exit", "x": 62, "y": 56, "title": "Victory!", "subtitle": "You found the exit!", "lines": ["story.ending lines"]}
```

`transform` puts a column of command blocks under the exit floor (facing down). A player on the `>` cell (feet volume `dx=dz=scale-1`, `dy=1`) triggers, in this order, each one only if the one before worked:

| Block | Command |
|---|---|
| repeating | `title ... subtitle` (only if the lobby marker exists) |
| chain | `title ... title`, gold |
| chain | `tellraw` with the `lines` (only when there are lines) |
| chain | `playsound minecraft:ui.toast.challenge_complete` |
| chain | `tp @s` to the lobby marker: back in front of the start plate, facing it |

Stepping on the plate again starts a new run (empty inventory, the kit chest refills on death only). The blocks are part of the model, so reset clears them.

## Reset

- A pad marker sits on the plate. `on_reset` removes plate and command blocks (ground blocks back) and the pad, entrance and lobby markers. Rebuilding does the same before placing a new plate.

Needs command blocks: fine in single player / LAN with cheats; a dedicated server needs `enable-command-block=true`.
