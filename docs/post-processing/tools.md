# Tool catalog

[↑ Post-processing](index.md)

The tools post-processing can place. Each one follows the [tool contract](../rules/tools.md): post-processing writes markers, a rule builds them. **Status** says whether the rule side exists.

The code side of this table is the registry, `postprocess/registry.py`: one `Tool` per row (marker kinds and the cell each needs, rule, checker, status) and the ordered list of placement steps (`PLACERS`: start_room, locks, monsters, forge, items, exit, decoration) that `postprocess.run` calls. `tests/test_registry.py` keeps both in step: every tool has a row here, and its **Status** cell (links aside) is `Tool.status`.

| Tool | Places | Markers (`kind`) | Main parameters | Anchors | Rule | Status |
|---|---|---|---|---|---|---|
| `colored_lock` | locked door + its key | `lock` (door `+`), `key` (floor) | `color` (red, blue, yellow, green) | cut edge on the critical path; key on the start side | [locks](../rules/locks.md) | done: [placement](locks.md) and rule |
| `monster` | one or more mobs at a spot | `monster` | `mob`, `count`, `name` | `M` markers, rooms off the critical path | [monsters](../rules/monsters.md) | done: [placement](monsters.md) and rule |
| `boss` | a named, stronger mob | `monster` (with `boss`, `health`, `drops`) | `mob`, `name`, `health`, `drops` | far from `<` by default; `behind`, `in_room`... ([monster placement](monsters.md#bosses)) | [monsters](../rules/monsters.md) | done: [placement](monsters.md#bosses) and rule (one drop) |
| `item` | an item in a chest or a barrel | `chest` | `item`, `count`, `in` (`chest`, `barrel`; `floor` is a chest for now) | room wall cells; constraints ([items](items.md)) | [objects](../rules/objects.md) | done: [placement](items.md) and rule (in a chest or barrel) |
| `special_item` | a unique named item (artifact, quest item) | `chest`, or a boss's `drops` | `id`, `item`, `name`, `lore`, `glint`, `in` | room wall cells, behind a lock ([items](items.md)) | [objects](../rules/objects.md) | done: [placement](items.md) and rule (in a chest, or a boss drop) |
| `book` | a written book with text | `book` | `title`, `author`, `pages`, `in` (`lectern`, `chest`), `wall` | [first room](start-room.md); room wall cells, e.g. behind a lock to open a phase ([items](items.md)) | [objects](../rules/objects.md) | done: [placement](items.md) and rule |
| `chest` | a chest with given items | `chest` | `items` (list of `{item, count, components}`), `wall`, `container`, `name` | start room, forge room, `item` / `special_item` entries, [loot](items.md#loot-filler) | [objects](../rules/objects.md) | done: first room kit, forge, items and loot; rule |
| `furnace` | a furnace with fuel, a crafting table | `furnace`, `crafting_table` | `fuel`, `wall` | forge room | [objects](../rules/objects.md) | done: [forge room](special-rooms.md) and rule |
| `exit` | the victory at `>`: title, story ending, back to the start | `exit` | `title`, `subtitle`, `lines` | `>` | [start_teleport](../rules/start-teleport.md) | done: [placement](special-rooms.md) and rule |
| `sign` | a sign with short text | `sign` | `lines` (max 4), `wall` side | floor cell next to a wall; near doors and entrances | to write | todo |
| `trap` | one-cell trap | `trap` | `type`, `ammo`, `effect`, `target` | see [traps: placement rules](../design/traps/encoding-and-build.md#placement-rules) | [traps](../rules/traps.md) | rule done |
| `decor` | a decorative block (torch, banner, cobweb, barrel...) | `decor` | `item`, `block`, `slot`, `wall`, `height`, `room` | by room type, from YAML rulesets; see [decoration](decoration/index.md) | [decor](../rules/decor.md) | done |
| `puzzle` | a puzzle on a wall (lights-out, Simon, switchboard) and a locked chest with the key of a colored door | `puzzle` | `type`, `color`, `wall`, `chest`, `params` (solution data) | a room on the start side of the lock: wall span 2 cells (lights-out), 4 cells (Simon), clear floor about 4x5 cells (switchboard); see [redstone plan](../design/puzzles/redstone-plan.md#5-placement-in-post-processing) | [puzzles](../rules/puzzles.md) | done: [placement](locks.md#puzzle-keys) and rule |

## Notes per tool

- **Text** (`book`, `sign`): the text comes from the adventure description, never from the generator. The rule handles Minecraft limits (sign line width, page length) by wrapping or splitting; post-processing only checks that a sign text has at most 4 lines.
- **Special items** use `custom_data {mcgen_item:"<dungeon>:<id>"}` for identity, like keys. Then a later lock or puzzle can require them.
- **Monsters**: kid-friendly default is weak mobs, no spawners that never stop. `count` is fixed at build time.
- **Existing markers** `C M B A F` from prefabs are **anchors**. Post-processing fills them (gives a chest its contents, an `M` its mob). It can also add new markers on free floor cells.

## Adding a tool

1. Write the rule in `rules/` with `TOOL` and a grid check ([how](../rules/index.md#adding-a-rule)).
2. Register it in `postprocess/registry.py` (`TOOLS`; a `Placer` in `PLACERS` when post-processing places it), add a row here with the same status, and the marker shape to [Output](output.md) and the sidecar schema.
3. Add its constraints to [Checks](checks.md) if it affects reachability.
