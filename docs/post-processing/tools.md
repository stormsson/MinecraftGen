# Tool catalog

[↑ Post-processing](index.md)

The tools post-processing can place. Each one follows the [tool contract](../rules/tools.md): post-processing writes markers, a rule builds them. **Status** says whether the rule side exists.

| Tool | Places | Markers (`kind`) | Main parameters | Anchors | Rule | Status |
|---|---|---|---|---|---|---|
| `colored_lock` | locked door + its key | `lock` (door `+`), `key` (floor) | `color` (red, blue, yellow, green) | cut edge on the critical path; key on the start side | [locks](../rules/locks.md) | rule done |
| `monster` | one or more mobs at a spot | `monster` | `mob`, `count`, `name` | `M` markers, rooms off the critical path | [monsters](../rules/monsters.md) | done: [placement](monsters.md) and rule |
| `boss` | a named, stronger mob | `boss` | `mob`, `name`, `health`, `drops` | `B` marker, prefab tagged `boss`, far from `<` | to write | todo |
| `item` | an item in a chest or on the floor | `item` | `item`, `count`, `in` (`chest`, `barrel`, `floor`) | `C` markers, dead ends | to write | todo |
| `special_item` | a unique named item (artifact, quest item) | `special_item` | `id`, `item`, `name`, `lore`, `enchantments`, `in` | `A` altar, treasure prefabs, behind a lock | to write | todo |
| `book` | a written book with text | `book` | `title`, `author`, `pages`, `in` (`lectern`, `chest`), `wall` | `A` altar, room near a lock it explains; start room | [objects](../rules/objects.md) | rule done; placed for the [first room](start-room.md) only |
| `chest` | a chest with given items | `chest` | `items` (list of `{item, count}`), `wall` | start room | [objects](../rules/objects.md) | rule done; placed for the [first room](start-room.md) kit |
| `sign` | a sign with short text | `sign` | `lines` (max 4), `wall` side | floor cell next to a wall; near doors and entrances | to write | todo |
| `trap` | one-cell trap | `trap` | `type`, `ammo`, `effect`, `target` | see [traps: placement rules](../design/traps/encoding-and-build.md#placement-rules) | [traps](../rules/traps.md) | rule done |
| `decor` | a decorative block (torch, banner, cobweb, barrel...) | `decor` | `item`, `wall`, `slot`, `color`, `room` | wall cells off the critical path, by room type; see [decoration](decoration/index.md) | to write | todo (design done) |
| `puzzle` | lever puzzle, puzzle room | `puzzle`, `gate` | `kind`, `solution`, `opens` | see [puzzles: generation](../design/puzzles/generation.md) | to write | todo (design done) |

## Notes per tool

- **Text** (`book`, `sign`): the text comes from the adventure description, never from the generator. The rule handles Minecraft limits (sign line width, page length) by wrapping or splitting; post-processing only checks that a sign text has at most 4 lines.
- **Special items** use `custom_data {mcgen_item:"<dungeon>:<id>"}` for identity, like keys. Then a later lock or puzzle can require them.
- **Monsters**: kid-friendly default is weak mobs, no spawners that never stop. `count` is fixed at build time.
- **Existing markers** `C M B A F` from prefabs are **anchors**. Post-processing fills them (gives a chest its contents, an `M` its mob). It can also add new markers on free floor cells.

## Adding a tool

1. Write the rule in `rules/` with `TOOL` and a grid check ([how](../rules/index.md#adding-a-rule)).
2. Add a row here and the marker shape to [Output](output.md).
3. Add its constraints to [Checks](checks.md) if it affects reachability.
