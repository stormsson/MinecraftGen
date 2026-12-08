# Rule: objects (tools `book`, `chest`; forge furniture)

[↑ Rules](index.md)

Furniture with content, from post-processing markers. This rule is a [tool](tools.md): it builds what the markers say and decides nothing.

## Markers (sidecar JSON, map cell coords)

```json
{"kind": "book",  "x": 3, "y": 1, "in": "lectern", "wall": "n", "title": "Read me first!", "author": "The village rabbits", "pages": ["Hello, hero!"]}
{"kind": "chest", "x": 5, "y": 1, "wall": "n", "items": [{"item": "minecraft:stone_sword", "count": 1}]}
```

- `wall`: the side of the cell (`n`, `s`, `e`, `w`) that touches a wall. The block stands against that wall and faces away from it.
- `book` with `in: chest` is a chest that holds the book.
- `chest` without `items` (a plain `C` anchor) is left alone: the exporter builds its default loot chest.
- `chest` may set `container` (`chest` default, or `barrel`) and `name` (shown when opened). Custom treasures use this, e.g. the materials box.

```json
{"kind": "furnace", "x": 6, "y": 1, "wall": "n", "fuel": {"item": "minecraft:coal", "count": 8}}
{"kind": "crafting_table", "x": 7, "y": 1, "wall": "n"}
```

- `furnace`: facing away from the wall, `fuel` in the fuel slot. `crafting_table`: the plain block.

## What it builds

- **Lectern** with a written book (`written_book_content`, 1.21.5+ SNBT), open at page 1. Pages longer than 200 characters are split at spaces.
- **Chest** with the items in slots 0, 1, 2... Max 27 stacks, count 1 to 64.
- All blocks go into the model, so the normal build places them and reset clears them.

## Refill on death (start kit)

A `chest` marker with `"refill": "death"` (post-processing sets it on the start kit, always) also gets:

| Where | What |
|---|---|
| `on_start` | `scoreboard objectives add mcgen.deaths.<dungeon> deathCount`, old scores cleared |
| command blocks under the chest floor | repeating: when any player has a death, `data merge block` puts the full kit back in the chest (leftovers replaced, so it never doubles); chain: reset the scores |
| | repeating: a player within 6 blocks without tag `mcgen.spawn.<dungeon>` gets `spawnpoint` on the entrance marker of [start_teleport](start-teleport.md); chain: add the tag (once per player) |
| `on_reset` | spawn point back where the player stands (at home after a reset), tag and objective removed |

Needs command blocks, like [locks](locks.md). Without `start_teleport` there is no entrance marker, so the spawn point is not set (the refill still works).

Enable with `"rules": [..., "objects"]`.
