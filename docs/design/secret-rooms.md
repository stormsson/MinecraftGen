# Secret rooms

[↑ Design](index.md)

Status: **concept and plan**. No code yet.

A secret room is a small room hidden behind what looks like a plain wall. Finding it is optional and gives a reward. For players aged 10-12: there is always a hint, it never hurts, and the adventure can be finished without it.

## Concept

### What the player sees

1. A room with a small clue: a cracked brick, a lone button, an odd bookshelf, a sign ("Some walls are not what they seem...").
2. They act on the clue: press, break, or put a book in.
3. The wall opens with a sound. Behind it: a small room with a treasure chest and some decoration.

### Rules

| # | Rule |
|---|---|
| R1 | Optional. Nothing needed to finish the adventure (keys of required locks, required items, the exit) is placed in a secret room. |
| R2 | Always a hint near the secret door: visible from the room, at most 4 cells away. |
| R3 | No monsters inside (kids: a surprise reward, not a surprise attack). |
| R4 | Seeded, like everything else: same seed, same secret. |
| R5 | The grid is not changed. The secret is a marker on an existing door cell `+`. |
| R6 | The dungeon map (kit) shows the secret door as a wall, so the map does not spoil it. |

### Where: no new map glyph

Post-processing does not change the grid ([principles](../post-processing/index.md#principles)). Instead, it picks a **dead-end room** that already exists and turns its only door into a secret door:

- a zone of `MapInfo` with exactly one door cell `+` leading to it (doors split zones);
- not the zone of `<` or `>`, not on the main path, not behind or holding a lock;
- small: 4 to 40 cells;
- the door is not a lock (`kind: lock` marker) and not needed to reach any other zone (it is the only way in, and nothing else is behind it).

Maps with rooms and doors (`basic`, `roguey`, `city`, prefabs) have many such rooms. Caves and mazes have few doors: there, no secret room is placed and a warning says so.

### Opening styles

All three use command blocks under the floor, like [locks](../rules/locks.md) and the [start plate](../rules/start-teleport.md). No redstone wiring to break.

| Style | Clue | How it opens | Build |
|---|---|---|---|
| `button` (default) | a stone button on a wall next to the door | press the button | door cell = wall blocks; the button is on a command block's face; impulse block: `fill` the door blocks with air, `playsound block.piston.extend` |
| `cracked_wall` | the door cell is cracked stone bricks | break it with a pickaxe | door cell = `cracked_stone_bricks`; the kit (or a chest in the room) gets a pickaxe with `can_break: cracked_stone_bricks` so it works in Adventure mode too |
| `book` | a chiseled bookshelf with one empty slot, and a sign "Put the right book back" | put the named book (found elsewhere in the dungeon) in the shelf | repeating block: `execute if block ... chiseled_bookshelf[slot_N_occupied=true]` then `fill` air, `playsound` |

`button` is the easiest and goes first. `book` turns the secret into a small quest: the book can be placed with `before`/`near` like a key.

The door stays open until the dungeon is reset or rebuilt (the build puts the wall back).

### Inside

- A treasure chest: `reward` stacks from the description, or a [custom treasure](../post-processing/special-rooms.md#custom-treasures) (e.g. the materials box).
- Decoration: a `secret` room type ([decoration rulesets](../post-processing/decoration/rulesets.md)): candles, cobwebs in corners, a skull. Matched by `tags: [secret]`.

## Adventure description

A new content tool, `secret_room`:

```yaml
content:
  - id: hidden_armory
    tool: secret_room
    style: button              # button | cracked_wall | book
    hint: ["Some walls", "are not what", "they seem..."]   # sign text, optional (else a default)
    reward:
      - {item: golden_apple, count: 2}
      - {item: diamond, count: 3}
    distance: far              # shared placement vocabulary: close | far, path: side, behind: <lock>
  - id: old_diary
    tool: book                 # with style: book, the key book
    title: "The old diary"
    pages: ["..."]
```

With `style: book`, a `book` entry field `opens: hidden_armory` names the book that opens it.

Cross-checks: `secret_room` never `required: true`; no lock key or required item uses `in_room` / `near` pointing into it; the `opens` book exists and is not inside the same secret room.

## Markers (sidecar JSON)

```json
{"kind": "secret_door", "id": "hidden_armory", "x": 40, "y": 12, "style": "button", "room": 7, "clue": {"x": 41, "y": 11, "wall": "n"}}
{"kind": "chest", "id": "hidden_armory_reward", "x": 38, "y": 10, "wall": "w", "items": [...], "source": "hidden_armory"}
{"kind": "sign", "x": 42, "y": 11, "wall": "n", "lines": ["Some walls", "are not what", "they seem..."]}
```

## Implementation plan

| Step | What | Files |
|---|---|---|
| 1 | Find dead-end rooms: zones with one door, door not needed to reach other zones, size 4-40, not on the main path. Pure function, unit tests on small grids. | `postprocess/mapinfo.py` (`dead_end_rooms(info)`) |
| 2 | Schema and cross-checks for `secret_room` (and `opens` on `book`). | `postprocess/schema/adventure.schema.json`, `postprocess/description.py`, `tests/test_description.py` |
| 3 | Placement: pick a room (own generator `"{seed}:secret:{id}"`, like the forge), write `secret_door`, reward `chest`, hint `sign` markers. Other tools skip cells of secret rooms for required content. | `postprocess/special_rooms.py`, `postprocess/__main__.py` |
| 4 | Rule `secrets`, style `button`: wall on the door cell (materials-styled), button + command blocks, open = `fill` air + sound. Rebuild/reset restore the wall. | `rules/secrets.py`, `rules/__init__.py`, `tests/test_secrets.py` |
| 5 | Dungeon map: draw `secret_door` cells as wall. | `postprocess/dungeon_map.py` |
| 6 | Styles `cracked_wall` (pickaxe with `can_break`) and `book` (chiseled bookshelf check). | `rules/secrets.py` |
| 7 | Decoration room type `secret` (after the decoration code lands). | `postprocess/decor/rooms/secret.yaml` |
| 8 | Docs: rule page, tool catalog, authoring guide; add one secret room to `golden_carrot.yaml` and test in game. | `docs/rules/secrets.md`, `docs/post-processing/tools.md`, `authoring-guide.md` |

Steps 1-5 give a working first version (`button` only). Each step is a small PR with tests.

## Open points

- How many per dungeon: one per `secret_room` entry, or also a filler (`rooms: [secret]`)?
- Should a secret door close again after a while (repeating block, timer), or stay open until reset? Proposal: stay open.
- Monsters' filler and loot filler must skip secret rooms (R3): needs the room list from step 1 before monsters are placed, or a re-check after. Proposal: compute dead-end rooms once in `analyse`, reserve the chosen ones before monsters.
- `cracked_wall` in Survival: any pickaxe works, so the secret is easier. Fine for kids.
