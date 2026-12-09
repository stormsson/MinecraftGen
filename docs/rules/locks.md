# Rule: locks (tool `colored_lock`)

[↑ Rules](index.md)

A door that opens only for a player who carries the key of its color. Up to 4 colors per dungeon: red, blue, yellow, green. This rule is a [tool](tools.md): it builds what the markers say and decides nothing.

## Markers (sidecar JSON, map cell coords)

```json
"markers": [
  {"kind": "lock", "x": 7, "y": 2, "color": "red"},
  {"kind": "key",  "x": 3, "y": 1, "color": "red"}
]
```

- `lock` on a door cell (`+`). `key` on a walkable floor cell. Several keys of one color are allowed (spare keys).
- The generator checks the level with `rules.locks.check_access(rows, markers)`: it returns a list of problems (missing key, key behind its own door, exit unreachable, bad cell or color), empty when the level is solvable.

## What it builds

All blocks go into the model in `transform`, so the normal build places them and reset clears them. No exporter change.

- The door leaves become **iron doors** (no opening by hand), framed in `<color>_concrete`: floor under, lintel over, side posts.
- The key is a **chest** with a tripwire hook: `custom_data {mcgen_key:"<dungeon>:<color>"}`, colored name and lore from the key (or puzzle) marker's `name` and `lore`, which post-processing writes in the adventure's language ("Chiave rossa", "Apre la porta rossa"; or the description's `key.name` / `key.lore`); without them "Red key", "Opens the red door". Glint, stack size 1. Quotes and accents are escaped for SNBT / JSON.
- Under the door floor, a column of command blocks (`TrackOutput:0b`, no chat spam):
  1. repeating: `execute as @a[distance=..4] if items entity @s container.* *[minecraft:custom_data~{mcgen_key:"<dungeon>:red"}] run fill <door> minecraft:air replace minecraft:iron_door`
  2. chain, conditional: door sound
  3. chain, conditional: particles

  The key works from anywhere in the inventory. The door disappears and stays open. The key is kept.

## Options (`export` section)

| Option | Default | Meaning |
|---|---|---|
| `locks_text` | `"snbt"` | key name syntax: `snbt` for Minecraft 1.21.5+, `json` for 1.21 to 1.21.4 |
| `locks_reach` | `4` | distance from the command block (2 blocks under the door floor) that opens the door |

## Notes

- Enable with `"rules": [..., "locks"]`. Without lock or key markers it does nothing.
- Needs command blocks enabled (same as `start_teleport`) and Adventure mode, otherwise the player digs around the door.
- Keys from another dungeon do not open these doors (dungeon id in the key).
- Invalid markers do not stop the build: they show as export warnings.
