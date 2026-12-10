# Authoring guide: story to adventure YAML

[↑ Post-processing](index.md)

A self-contained guide for writing an adventure description. It is written for an LLM in a separate conversation. Paste this whole page as the prompt, add your story idea, and ask for the YAML. A human author can use it the same way.

For full reference, see [Adventure description](adventure-description.md) and the schema `postprocess/schema/adventure.schema.json`. When this guide and the schema disagree, the schema wins.

---

## 1. Your task

You write **one YAML file** that describes the content of **one Minecraft dungeon**: the story text, locked doors and their keys, monsters, a boss, items, special items, books and signs.

You do **not** design the map. The map is generated separately. A program called *post-processing* reads your YAML and finds cells for each entry on whatever map it gets. So:

- **Never write coordinates, room sizes, or directions** ("third room on the left"). Use the placement constraints in section 4 instead.
- Describe **what** and **in which order the player meets it**, not **where**.
- Output **only the YAML**, valid against schema version 1. No prose before or after it, unless asked.

## 2. File structure

```yaml
schema_version: 1            # always 1
title: The Lost Lantern      # max 60 chars
language: en                 # 2 letters: en, it, ...  One language per file.
audience: kids               # kids (default) or normal

story:
  intro: ["line", "line"]    # shown at the start
  ending: ["line"]           # shown at the exit

start:                       # the first room (optional)
  book:                      # intro book on a lectern; without it, story.intro is used
    title: How to begin      # max 32 chars
    pages: ["page", "page"]
  kit:                       # starting items in a chest, max 26 stacks
    - {item: torch, count: 8}
    - {item: potion, potion: healing, count: 3}   # potion type; one slot per potion
  map: true                  # a dungeon map in the kit chest (default true)

monsters:                    # filler mobs for empty spots
  amount: few                # none | few | some | many
  mobs: [slime, spider]

loot:                        # filler items for empty chests
  amount: some               # none | few | some | many
  items:
    - {item: bread, count: 3}

rooms: [forge]               # optional special rooms: forge (furnace with coal, crafting table, materials box)

decoration:                  # optional: torches, banners, cobwebs... chosen by room type
  amount: some               # none | few | some | many (default some)
  rooms: [library, crypt]    # optional: only these generic room moods (plain, storage, library, abandoned, crypt)

content:                     # the named things of the story, in a list
  - id: ...
    tool: ...
```

Only these top-level keys exist: `schema_version`, `title`, `language`, `audience`, `story`, `start`, `monsters`, `loot`, `rooms`, `decoration`, `content`. Unknown keys are errors.

## 3. Content entries (tools)

Every entry has `id` (snake_case, unique, `^[a-z][a-z0-9_]*$`, max 40), `tool`, optionally `required: true` (default false) and `note` (a free comment, ignored). Unknown fields are errors.

| Tool | Use it for | Required fields | Optional fields |
|---|---|---|---|
| `colored_lock` | a locked door **and** its key | `color`: red, blue, yellow, green | `key: {name, lore, spare, <constraints>}` says where the key goes; `door_sign`: sign lines next to the door |
| `monster` | a named group of mobs | `mob` | `count` 1-5 (default 1), `name` |
| `boss` | the big enemy | `mob`, `name` | `health` 1-200, `drops`: list of `{item, count}` stacks or ids of `special_item` entries (only the first one is built: give the boss one drop) |
| `item` | an ordinary item | `item` | `count` 1-64 (default 1), `in`: chest (default), barrel, floor |
| `special_item` | a unique, named quest item | `item`, `name` | `lore` (lines), `glint` true/false, `in`: chest (default), barrel, floor, `drop` |
| `book` | longer text: diary, letter, clue | `title` (max 32), `pages` (list of strings) | `author`, `in`: lectern (default), chest |
| `sign` | short text on a wall | `lines`: 1 to 4 lines, **max 15 chars each** | |

- `mob` and `item` are Minecraft ids (`zombie`, `golden_apple`), with or without `minecraft:`.
- `special_item` with `in: drop` is not placed on the map: a `boss` must list its id in `drops`.
- Constraints on a `colored_lock` entry place the **door**. Constraints inside its `key:` place the **key**.

## 4. Placement constraints (instead of coordinates)

Any entry (and any `key:`) can use these:

| Constraint | Meaning |
|---|---|
| `near: <id>` | within a few cells of another entry |
| `behind: <lock id>` | only reachable after that lock |
| `before: <lock id>` | reachable without that lock |
| `in_room: <tag>` | inside a prefab room with that tag: `boss`, `treasure`, `altar`, `fountain`, `monsters` |
| `path: main` / `path: side` | on or off the critical path from the entrance `<` to the exit `>`. Never write `on`/`off`: YAML reads them as booleans |
| `distance: close` / `distance: far` | relative distance from the entrance `<` |

Use as few constraints as the story needs. Every constraint makes placement harder on small maps.

## 5. Rules you must follow

**Structure**

- One `colored_lock` per color, **max 4 locks** per dungeon.
- **Keys before locks**: a key must never be `behind` its own door. A key for door B may be `behind` door A only if door A's key is reachable without door B. No loops.
- `behind` and `before` must name a `colored_lock` id.
- Every `near`, `behind`, `before` and `drops` reference must point to an existing id.
- Mark the story's spine as `required: true` (boss, the goal item). Flavor content (extra monsters, signs) stays optional, so a small map can skip it.
- **Locks are optional.** A map does not need any: a `colored_lock` without `required` that finds no place (open caves, forests and swamps have no chokepoint) is skipped with its key and a warning, and the adventure still builds; entries `behind` it are then placed as if it were not there. `required: true` on a lock means "stop the build if this door cannot be placed": use it only when the adventure makes no sense without it, and only on maps with rooms and corridors (see [locks placement](locks.md)).

**Kid-safe (`audience: kids`, the default)**

- Mobs only from this list: `zombie, husk, drowned, skeleton, stray, spider, cave_spider, slime, silverfish, zombie_villager, pillager, vindicator`. Anything else (creeper, witch, warden, ...) is an error.
- Keep monsters few. Prefer `path: side` for monster groups, so the main route is not a fight after fight. Prefer `monsters.amount: few`.
- Boss `health` around 20-60 for young kids.
- No soft-locks: give the first key `spare: true`. Keys are never consumed and doors stay open, so the player can't get stuck.
- Signs and books: short, friendly, clear. Say what to do: "Find the RED key". No scary or violent text.
- The door and its key share a color: say the color in the key `name` and in `door_sign`.

**Text limits**

- `title` max 60, book `title` max 32, sign lines max 15 chars and max 4 lines. Count characters before writing a sign.
- Quote strings that contain `:` or start with a special character.

## 6. Recipe: story to YAML

1. **Write the story in 3-5 sentences.** Who is the hero, what is the goal, who is in the way.
2. **Find the goal.** Usually a `special_item` (`required: true`), in a chest at the end or dropped by the boss (`in: drop`).
3. **Find the boss**, if any. Put it `behind` the last lock and `in_room: boss`. List the goal in `drops` if the boss carries it.
4. **Build the chain of doors**, 1 to 3 for kids. Door 1's key is `distance: close` and `spare: true`. Each next key is `behind` the previous door. Each next door is `behind` the previous door.
5. **Add helpers before the first door**: a `book` with the clue (`distance: close`), maybe a useful `special_item` or `item` (`before: <first door>`).
6. **Add danger**: 1-3 `monster` groups, `path: side`, `behind` some door. Then set `monsters` (filler) to `few`.
7. **Add signs**: a `door_sign` on every lock, and a warning `sign` `near` the boss's door.
8. **Add filler loot**: `loot.amount` and 2-4 simple stacks (bread, torches, arrows).
9. **Write `story.intro` and `story.ending`**: 1-3 lines each.
10. **Check yourself against section 5**: ids unique and referenced correctly, keys before locks, kid mob list, sign lengths.

## 7. Worked example

Story: *A storm blew out the lighthouse lantern, and the ships are lost. The lantern is hidden in the old mine, guarded by Captain Bones, a skeleton pirate. A friendly miner left notes. Find the yellow key, open the mine, then find the green key to reach the captain.*

```yaml
schema_version: 1
title: The Lost Lantern
language: en
audience: kids

story:
  intro:
    - "The lighthouse lantern is gone, and the ships are lost!"
    - "Captain Bones took it into the old mine."
  ending:
    - "The lantern shines again. The ships come home safe!"

monsters:
  amount: few
  mobs: [slime, cave_spider]

loot:
  amount: some
  items:
    - {item: bread, count: 3}
    - {item: torch, count: 8}

content:
  - id: miner_notes
    tool: book
    title: Miner's notes
    author: Old Miner
    distance: close
    pages:
      - "The mine has two doors. First yellow, then green."
      - "The green key is in my treasure room, past the yellow door."

  - id: yellow_door
    tool: colored_lock
    color: yellow
    key:
      name: Yellow key
      lore: ["Opens the yellow door"]
      spare: true
      distance: close
    door_sign: ["YELLOW key", "opens me"]

  - id: pickaxe
    tool: special_item
    item: iron_pickaxe
    name: Miner's pickaxe
    lore: ["Still sharp!"]
    glint: true
    before: yellow_door

  - id: green_door
    tool: colored_lock
    color: green
    behind: yellow_door
    key:
      name: Green key
      behind: yellow_door
      in_room: treasure
    door_sign: ["GREEN key", "opens me"]

  - id: mine_spiders
    tool: monster
    mob: cave_spider
    count: 2
    behind: yellow_door
    path: side

  - id: captain_bones
    tool: boss
    mob: skeleton
    name: Captain Bones
    health: 40
    behind: green_door
    in_room: boss
    drops: [lantern]
    required: true

  - id: lantern
    tool: special_item
    item: lantern
    name: Lighthouse lantern
    lore: ["Bring it back to the lighthouse"]
    glint: true
    in: drop
    required: true

  - id: boss_warning
    tool: sign
    near: green_door
    lines: ["Captain Bones", "is near!"]
```

## 8. Validate

Save the YAML (for example as `examples/adventures/lost_lantern.yaml`; that folder is git-ignored, adventures stay local). Then, from the repo root, with `.venv` active:

```
pip install -e .[postprocess]
python -c "from postprocess import load_description; load_description('examples/adventures/lost_lantern.yaml'); print('ok')"
```

`load_description(path)` returns the description with defaults filled in, or raises `DescriptionError` that lists **every** problem: schema errors (unknown field, wrong type, sign line too long) and the checks the schema cannot do (missing references, key behind its own door, lock loops, more than 4 locks, mobs not allowed for kids, `in: drop` items without a boss).

If you are the LLM: when the user pastes errors back, fix only what they list and output the full YAML again.

Full sample in the repo: `tests/fixtures/golden_carrot.yaml`.
