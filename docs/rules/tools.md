# Tools

[↑ Rules](index.md)

A **tool** is a game concept that the adventure generator can use without knowing how it is built in Minecraft. It splits the work in two:

| Side | Owns | Example (colored lock) |
|---|---|---|
| [Post-processing](../post-processing/index.md) (`postprocess`) | *where* and *with which parameters*, plus the constraints | "this door opens only with the red key; the red key is in the dead-end room" |
| Rule (`rules/`) | *how*: blocks, items, commands | iron door, red frame, key chest, command blocks |

The contract between them is the sidecar JSON `markers` list: one entry per tool instance, `kind` + map cell `x`, `y` + parameters.

Each tool rule module exposes:

- `TOOL`: a dict with name, rule name, parameters and allowed values, limit per level, marker shapes, constraints. Post-processing and the tests use it instead of copying values (e.g. lock colors and max locks).
- A pure check on the map grid (no Minecraft), so post-processing can reject or retry a seed. For locks: `check_access(rows, markers)`.

## Tools

| Tool | Rule | Markers | Constraint check |
|---|---|---|---|
| `colored_lock` | [locks](locks.md) | `lock`, `key` with `color` | `check_access` |
| `book`, `chest` | [objects](objects.md) | `book` with `title`, `pages`; `chest` with `items` | none |
| `monster` | [monsters](monsters.md) | `monster` with `mob`, `count`, `name` | placement keeps them away from `<` |
| `trap` | [traps](traps.md) | `trap` with `type`, `ammo`, `effect`, `target` | `check_traps` |
| `puzzle` | [puzzles](puzzles.md) | `puzzle` with `type`, `color`, `wall`, `chest`, `params` | counts as a key in `check_access` |
| `decor` | [decor](decor.md) | `decor` with `item`, `block`, `slot`, `wall` | reachability kept by post-processing |

Puzzle types: `lights_out`, `simon`, `switchboard` (`rules.puzzles.TYPES`). Next candidates (see [design](../design/index.md)): reward vaults.
