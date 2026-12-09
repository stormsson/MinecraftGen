# Adventure description

[↑ Post-processing](index.md)

What to put in one dungeon: story, locked doors and keys, monsters, a boss, items, books and signs. It is written somewhere else (by hand or by an LLM) and read by post-processing, which finds cells for it on the map.

- **Format**: YAML, checked by a JSON Schema (draft 2020-12). Decided 2026-12-08; options considered are at the end.
- **Schema**: `postprocess/schema/adventure.schema.json`
- **Loader**: `postprocess.load_description(path)` returns the dict with defaults filled, or raises `DescriptionError` with every problem found.
- **Sample**: [`examples/adventures/golden_carrot.yaml`](../../examples/adventures/golden_carrot.yaml)
- **Full adventure** (Italian, three phases, puzzles, bosses, loot): [`examples/adventures/la_cripta_dei_tre_sigilli.yaml`](../../examples/adventures/la_cripta_dei_tre_sigilli.yaml), build with `--seed 1`.
- **Test fighting adventure** (Italian, three phases): [`examples/adventures/prova_del_guerriero.yaml`](../../examples/adventures/prova_del_guerriero.yaml), on the map `basic_124_guerriero.txt`. Its doors, keys, phase lecterns and treasure chest are hand-placed markers in the map's `.json`, because post-processing does not place them yet.
- **Needs**: `pip install -e .[postprocess]` (PyYAML, jsonschema). The generator and exporter do not need them.

Rules:

- **No map coordinates.** One description works on many maps.
- **One file per dungeon.** A multi-level adventure will be a later wrapper file that lists levels.
- **One language per file** (`language`). A translation is another file.

## Top level

| Field | Type | Required | Default | Notes |
|---|---|---|---|---|
| `schema_version` | `1` | yes | | for later migrations |
| `title` | text, max 60 | yes | | |
| `language` | 2 letters (`en`, `it`) | no | `en` | |
| `audience` | `kids` \| `normal` | no | `kids` | `kids` turns on the mob whitelist and the [kid-friendly checks](checks.md#kid-friendly-checks-option-on-by-default) |
| `story.intro`, `story.ending` | list of text lines | no | | `intro`: the start book when `start.book` is missing. `ending`: shown in chat at the exit, under the victory title ([special rooms](special-rooms.md#exit-victory)) |
| `start` | `{book: {title, author, pages}, kit: [stack], map}` | no | | the [first room](start-room.md): lectern with the intro book, chest with the kit (max 26 stacks: one slot is for the map). Without `book`, `story.intro` is used. `map` (default `true`): a dungeon map in the kit chest |
| `monsters` | `{amount, mobs}` | no | | filler mobs for free `M` anchors and side rooms. `amount`: `none`, `few`, `some`, `many` |
| `loot` | `{amount, items: [stack]}` | no | | [loot chests](items.md#sources) (`few` 3, `some` 5, `many` 8), free `C` anchors first. A stack is `{item, count, potion}`. `potion` (optional) sets the potion type of a `potion`, `splash_potion`, `lingering_potion` or `tipped_arrow`, e.g. `healing`. Potions don't stack: a kit stack of 5 potions takes 5 slots |
| `rooms` | list: `forge` | no | `[]` | special rooms, one of each ([special rooms](special-rooms.md)). `forge`: a furnace with coal, a crafting table and a materials box |
| `decoration` | `{amount, rooms}` | no | `{amount: some}` | decorative blocks by room type, see [decoration](decoration/index.md). `amount: none` turns it off; `rooms` limits the generic room moods (`plain`, `storage`, `library`, `abandoned`, `crypt`) |
| `content` | list of entries | no | `[]` | the named things, see below |
| `map` | `{gen, seed, width, height, prefabs, prefab, prefab_tags, trim, params}` | no | | the map to build the adventure on, read only by the [one-command build](#map-block-the-one-command-build); post-processing ignores it |

## Content entries

Every entry has:

| Field | Notes |
|---|---|
| `id` | `snake_case`, unique in the file. Other entries refer to it |
| `tool` | one of the tools below ([tool catalog](tools.md)) |
| `required` | default `false`. Required and not placeable: post-processing fails. Optional: warning and skip |
| `note` | free comment, ignored |

and may use the [placement constraints](placement.md#constraint-vocabulary):

| Constraint | Meaning |
|---|---|
| `near: <id>` | within a few cells of another entry |
| `behind: <lock id>` | only reachable after that lock |
| `before: <lock id>` | reachable without that lock |
| `in_room: <tag>` | inside a prefab room with that tag: `boss`, `treasure`, `altar`, `fountain`, `monsters` (tags in `mcgen/prefabs/rooms.des`) |
| `path: main` \| `side` | on or off the critical path from the entrance `<` to the exit `>` (not `on`/`off`: YAML reads those as booleans) |
| `distance: close` \| `far` | relative distance from the entrance `<` |

### Fields per tool

Unknown fields are errors, so typos are caught.

| Tool | Required | Optional |
|---|---|---|
| `colored_lock` | `color`: red, blue, yellow, green | `key`: `{name, lore, spare, puzzle, difficulty, ` + constraints `}` for where the key goes; `door_sign`: sign lines next to the door |
| `monster` | `mob` | `count` 1-5 (default 1), `name` |
| `boss` | `mob`, `name` | `health` 1-200, `drops`: list of stacks or `special_item` ids |
| `item` | `item` | `count` 1-64 (default 1), `in`: chest (default), barrel, floor |
| `special_item` | `item`, `name` | `lore` lines, `glint`, `in`: chest (default), barrel, floor, `drop` (a boss drops it; not placed on the map) |
| `book` | `title` (max 32), `pages` | `author`, `in`: lectern (default), chest |
| `sign` | `lines`: 1 to 4, max 15 chars each | |

`mob` and `item` are Minecraft ids, with or without `minecraft:`. The [traps rule](../rules/traps.md) exists, but the description cannot place traps yet: the schema has no `trap` tool.

### Puzzle keys

A lock's key can come from a puzzle instead of a plain chest. The key then waits in a **locked chest next to the puzzle**, and solving the puzzle opens the chest. The door is unchanged. See the [puzzles rule](../rules/puzzles.md).

```yaml
- id: red_door
  tool: colored_lock
  color: red
  key: {puzzle: lights_out, difficulty: 2, distance: close}
```

| Field | Values |
|---|---|
| `puzzle` | `lights_out` (copper bulbs), `simon` (memory sequence), `switchboard` (levers and redstone) |
| `difficulty` | 1 to 3, default 1; only with `puzzle` |

- `spare: true` with `puzzle` is an error: the puzzle is the only source of that key.
- The placement constraints (`distance`, `near`, `before`, `path`...) say where the puzzle goes.
- Post-processing picks the room and the solution from the seed: [Puzzle keys](locks.md#puzzle-keys). When no room fits, the key is a plain key and the build warns.
- Sample with one door per puzzle type: [`examples/adventures/puzzle_test.yaml`](../../examples/adventures/puzzle_test.yaml) (roguey map, build with `--seed 4`; needs the `puzzles` rule in `config.json`).

## Map block: the one-command build

`map:` names the map the adventure is meant for, so one command generates, post-processes, checks and exports it:

```
python -m mcgen.build examples/adventures/golden_carrot.yaml [--out DIR] [--dry-run]
```

Post-processing ignores the block, so the same description still works on any other map with `python -m postprocess`. The fields are the `python -m mcgen` options:

| Field | Default | `python -m mcgen` | Notes |
|---|---|---|---|
| `gen` | required | `--gen` | generator name (`mcgen/generators` `GENERATORS`). A test keeps the schema enum in step |
| `seed` | `1` | `--seed` | generator seed. Also the default post-processing seed |
| `width`, `height` | `80`, `70` | `--width`, `--height` | 10 to 500. Some generators need more (`basic`: 72x64, `roguey`: 74x61) |
| `prefabs` | `0` | `--prefabs` | number of random prefab rooms, 0 to 20 |
| `prefab` | | `--prefab` | list of prefab names always placed |
| `prefab_tags` | | `--prefab-tags` | list of tags: random prefabs only with one of them |
| `trim` | `true` | `--no-trim` | `false` keeps the solid wall far from the floor |
| `params` | `{}` | `--param key=value` | generator params: strings, numbers, booleans. Not `prefabs`, `prefab`, `prefab_tags` (fields above). A param the generator does not take fails the build |

```yaml
map:
  gen: basic
  seed: 124
  prefabs: 4
```

The **post-processing seed** is not in the file: it is the build's `--seed` option, default the map seed. So a description pins its map, and `--seed` tries other placements on that same map. Options and output files: [export guide](../guides/export-to-minecraft.md#one-command-build).

## Checks the schema cannot do

`load_description` also checks:

- ids are unique; every `near`, `behind`, `before` and `drops` reference exists;
- `behind` and `before` point to a `colored_lock`; a key is never `behind` its own door;
- a key does not have both `spare` and `puzzle`, and `difficulty` needs `puzzle`;
- one lock per color, max 4 locks (`rules.locks.TOOL`); no loop of locks behind each other;
- `drops` ids are `special_item` entries with `in: drop`, and every `in: drop` item has a boss that drops it;
- with `audience: kids`, every mob is in `KID_MOBS`: zombie, husk, drowned, skeleton, stray, spider, cave_spider, slime, silverfish, zombie_villager, pillager, vindicator.

The schema is hand-written. Tests in `tests/test_description.py` check that its enums match the rules' `TOOL` dicts and `rules.puzzles.TYPES`. When there are more tools, generating the schema from the `TOOL` dicts may be worth it.

## Example

Short version; the full one is the [sample](../../examples/adventures/golden_carrot.yaml).

```yaml
schema_version: 1
title: The Golden Carrot
audience: kids
monsters: {amount: few, mobs: [slime, spider, zombie]}
content:
  - id: red_door
    tool: colored_lock
    color: red
    key: {name: Rusty red key, spare: true, distance: close}
    door_sign: ["Only the", "RED key", "opens me"]
  - id: grumble
    tool: boss
    mob: zombie
    name: Grumble the Zombie King
    behind: red_door
    in_room: boss
    drops: [golden_carrot]
    required: true
  - id: golden_carrot
    tool: special_item
    item: golden_carrot
    name: The Golden Carrot
    in: drop
    required: true
```

## Options considered

| Option | Pros | Cons |
|---|---|---|
| **A. YAML + JSON Schema (chosen)** | readable, comments, easy to validate | one more format |
| B. JSON + JSON Schema | strict, same as the sidecar | hard to write by hand, no comments |
| C. Markdown with front matter | story and data in one file | two parts to keep in sync |
| D. Free text, turned into A by an LLM | no format for the author | not reproducible unless the result is saved |

D can still be added on top: an LLM writes the YAML, and the YAML is saved and versioned.
