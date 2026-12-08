# First room

[↑ Post-processing](index.md)

Code: `postprocess/start_room.py`, `postprocess/dungeon_map.py`. Built by the [objects rule](../rules/objects.md). Runs before monster placement.

## From the description

```yaml
start:
  book: {title: Read me first!, author: The village rabbits, pages: ["Hello, hero!", "..."]}
  kit:
    - {item: stone_sword}
    - {item: bread, count: 5}
    - {item: potion, potion: healing, count: 5}   # 5 slots: potions don't stack
  map: true      # default: a dungeon map in the kit chest
```

- Without `start.book`, the book is one page made of `story.intro` (title = adventure title).
- Without a book and a kit, nothing is placed.

## Where

Everything must be in sight when the player arrives on `<`:

- Lectern and chest go on the walkable floor cells **nearest to `<`** (walk distance, max 15) that touch a wall. The block stands against the wall, so a corridor stays passable.
- Kept clear: `<` itself and the line where the [underground](../rules/underground.md) staircase will go: the direction with the longest open run from `<` (up to 3 cells), first in north, east, south, west order, as the rule picks it. 4 cells of that line stay free.
- No free cell: a warning, nothing placed.

Markers: `book` (`id: start_book`, `in: lectern`) and `chest` (`id: start_kit`, `items`, `refill: "death"`), both with `wall`.

**After a death** the start chest always gets the whole kit back (map included), and the player respawns on `<`, next to it. No switch: it is the default for every adventure. How: [objects rule](../rules/objects.md#refill-on-death-start-kit).

## Dungeon map

A vanilla map draws the highest block, so for an underground dungeon it shows the grass on top. Instead, post-processing draws the floor plan from the grid and writes it as a **locked map file**:

- `python -m postprocess` writes `<world>/data/map_<id>.dat` (world from `config.json`, like `mcexport`; `--world` and `--config` override; `--no-world` skips it) and a copy next to the output map (`<name>.map.dat`).
- The kit chest gets `filled_map` with `map_id` = that id, named "Dungeon map".
- Walls gray, floor white, doors brown, locked doors in their key color, `<` green, `>` gold, water blue, lava orange. North is up.
- **Export placement `fixed`** (`export.origin` in `config.json`): the map sits on the real blocks, like a vanilla map, with `trackingPosition`, so **the player arrow shows where you are**. 1 block per pixel when the dungeon fits in 128 blocks, else zoomed out (scale 1, 2...).
- Other placements: the build position is unknown when the file is written, so the map is a plan only (cropped, whole pixels per cell), no arrow.
- The id comes from the dungeon id and the plan (ids from 100000 up, far above the ids of normal maps). A changed plan gets a new id, because the game caches map files.
- Without a world in `config.json`, copy the `.map.dat` file by hand, or the map stays blank.
