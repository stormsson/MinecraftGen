# Special rooms

[↑ Post-processing](index.md)

Code: `postprocess/special_rooms.py`, `postprocess/treasures.py`. Runs after the [first room](start-room.md) and the [monsters](monsters.md).

## Exit: victory

Always, when the map has a `>`. Post-processing writes one `exit` marker on it:

```json
{"kind": "exit", "id": "exit", "x": 62, "y": 56, "title": "Victory!", "subtitle": "You found the exit!", "lines": ["..."]}
```

- `title`, `subtitle`: default texts in the description `language` (`en`, `it`; other languages get English).
- `lines`: `story.ending`, if the description has it.

The [start_teleport](../rules/start-teleport.md#end-victory-at-the-exit) rule builds it: when the player steps on `>`, a title, the ending text in chat and a sound, then the player goes back to the start, in front of the start plate. Stepping on the plate starts a new run with an empty inventory.

## Forge room

Opt-in: `rooms: [forge]` in the adventure description.

One room gets, side by side against its walls:

| Marker | What |
|---|---|
| `furnace` | a furnace with 8 coal in the fuel slot (enough to smelt 64 items) |
| `crafting_table` | a crafting table |
| `chest` (barrel) | the [materials box](#custom-treasures) |

Which room:

- a zone of `MapInfo` (doors split zones), not the zone of `<` and not the zone of `>`;
- 9 to 150 room cells (`openness >= ROOM_OPENNESS`): not a corridor, not a huge hall;
- at least 3 free wall cells: not taken by another marker, not the staircase line of `<`, not in front of a door;
- zones with no monster first, then zones off the main path. Ties: random.

The furnace goes on a random free wall cell, the table and the box on the 2 nearest ones.

**Seed.** The forge uses its own generator, `random.Random(f"{seed}:forge")`. The shared generator is not used, so adding a forge does not move the start kit or a single monster.

If no room fits, a warning: `forge: no room fits ..., skipped`.

## Custom treasures

A treasure is a named container with a fixed content, defined as data in `TREASURES` (`postprocess/treasures.py`). The `objects` rule builds it from a `chest` marker with `container` and `name`.

| Key | Container | Name (en / it) | Content |
|---|---|---|---|
| `materials_box` | barrel | Materials box / Cassa dei materiali | 6 raw iron, 16 cobblestone, 16 oak planks, 8 sticks, 4 string |

The materials box is a first basic set to make tools and weapons: smelt the raw iron in the forge furnace, then craft at the table (iron sword, stone tools, a bow). One always spawns in the forge room.

Adding a treasure: one entry in `TREASURES`, no other code. Placing treasures elsewhere (loot filler, `item` tool) comes with those tools.
