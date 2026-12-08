# Tools

[↑ Rules](index.md)

A **tool** is a game concept that the adventure generator can use without knowing how it is built in Minecraft. It splits the work in two:

| Side | Owns | Example (colored lock) |
|---|---|---|
| Generator (`mcgen`) | *where* and *with which parameters*, plus the constraints | "this door opens only with the red key; the red key is in the dead-end room" |
| Rule (`rules/`) | *how*: blocks, items, commands | iron door, red frame, key chest, command blocks |

The contract between them is the sidecar JSON `markers` list: one entry per tool instance, `kind` + map cell `x`, `y` + parameters.

Each tool rule module exposes:

- `TOOL`: a dict with name, rule name, parameters and allowed values, limit per level, marker shapes, constraints. The generator reads it instead of copying values.
- A pure check on the map grid (no Minecraft), so the generator can reject or retry a seed. For locks: `check_access(rows, markers)`.

## Tools

| Tool | Rule | Markers | Constraint check |
|---|---|---|---|
| `colored_lock` | [locks](locks.md) | `lock`, `key` with `color` | `check_access` |

Next candidates (see [design](../design/index.md)): traps, lever puzzles, reward vaults.
