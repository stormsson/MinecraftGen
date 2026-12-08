# Encoding and build

[↑ Traps](index.md)

How traps go from generator to world. Follows [ADR 0002](../../architecture/decisions/0002-map-format-ascii.md): grid stays simple, details go in the optional sidecar JSON.

## Map encoding (proposal)

| Glyph | Meaning |
|---|---|
| `^` | trap cell: floor with a hidden trigger. Same glyph as DCSS traps. |

The grid only says **where**. The sidecar JSON says **what**, keyed by cell coordinates (x = column, y = row).

> **Superseded.** The first proposal here (a `traps: [{at}]` list and `trap_defaults`) was not built. The real shape is a `markers` entry with `kind: trap`, and a marker without `type` is a `dart_plate` with wind charges. See [rules: traps](../../rules/traps.md).

- The rule derives the dispenser position from the walls around the cell. Generators stay ignorant of Minecraft.
- Multi-cell traps (pit, cage, collapsing floor) are prefabs with `@` attach points or NBT structures, placed with the content markers planned for [roadmap step 8](../../dcss-generator/roadmap.md).

## Placement rules

A post-processing pass (same family as [07 - Post-processing](../../dcss-generator/generators/07-post-processing.md)) can place traps automatically:

| Rule | Why |
|---|---|
| Only on floor `.` cells, never on `< > +` | keep entrances, exits and doors clean |
| Distance from `<` at least N cells (e.g. 6) | no trap on the first step |
| `dart_plate` / `potion` / `sculk`: cell must have a wall `#` neighbour (4-neighbourhood) | dispenser goes there, facing the cell |
| `tripwire`: cell with walls on both sides (N+S or E+W): a 1-wide corridor | hooks need walls facing each other |
| Prefer chokepoints: corridor cells, cells just after a door | the player must cross them |
| Not all on the critical path (BFS from `<` to `>`) unless non-lethal | no forced death |
| Budget per level: count and "danger points" by difficulty | controls frequency |
| Seeded RNG, like all generators | same seed, same traps |

## Building through the MCP

> **Decided** by [ADR 0003](../../architecture/decisions/0003-reader-emits-datapack.md): option B, a generated datapack. The MCP only runs `/reload` and `/function`. The text below is the original analysis.

The MCP in use (mineflayer-based, tools `place-block`, `dig-block`, `send-chat`, ...) places blocks like a player: from the bot inventory, orientation set by where the bot looks, no container contents. That is fine for walls and floors, **not for traps**: dispensers, hooks, observers and pistons need a `facing`, and dispensers need items.

Options, simplest first:

| Option | How | Pros | Cons |
|---|---|---|---|
| A. Commands via chat | `send-chat` with `/setblock x y z minecraft:dispenser[facing=east]` then `/item replace block x y z container.0 with minecraft:arrow 64` | uses the current MCP; exact block states | bot must be op / cheats on; one chat message per block, slow for big maps |
| B. Generated datapack | reader writes `data/<ns>/function/level1.mcfunction` with all `/fill` and `/setblock` lines; build with `/reload` + `/function <ns>:level1` (one chat message) | fast (thousands of blocks per tick), reproducible, no MCP limits, same file can rebuild a level | needs write access to the world folder (fine for local play); note the folder is `function/` (singular) since 1.21 |
| C. NBT structures | hand-made trap prefabs saved with a structure block, placed with `/place template` | exact copy of a working machine, any complexity | assets to maintain; rotation handling |

Recommendation: **B for the whole dungeon** (it also solves build speed, an open point in [Target](../../minecraft/target.md)), **C for multi-cell traps**. A is enough for a first test. This is a reader/architecture choice: worth an ADR.

## Build order

1. Walls, floor, ceiling.
2. Mechanisms (dispensers, pistons, hooks, command blocks) with explicit block states, then their contents.
3. Wiring (dust, repeaters).
4. Triggers last (plates, string), so nothing fires during the build and dust/hook states update correctly.
5. Verify a sample with `get-block-info` or `/data get block`.

Command blocks: set the command with NBT, e.g. `/setblock x y z minecraft:command_block{Command:"tp @p 10 64 20"}`. On a dedicated server `enable-command-block=true` is required; single player with cheats works out of the box.

## Example: dart plate at cell (12, 7), wall to the west

> **Historical.** This first idea used 1 cell = 1 block and a dispenser next to the plate. In game, a dart from the dispenser next to the plate misses the player. The built rule puts the dispenser in the wall across the cell and needs export scale 2. See [rules: traps](../../rules/traps.md).

Floor at height `y`, world origin `(X0, Z0)`, 1 cell = 1 block:

```mcfunction
setblock X0+11 y Z0+7 minecraft:dispenser[facing=east]
item replace block X0+11 y Z0+7 container.0 with minecraft:wind_charge 64
setblock X0+12 y Z0+7 minecraft:stone_pressure_plate
```

(The reader writes real numbers; `X0+11` is shorthand here.) The dispenser is adjacent to the plate, so no wiring is needed.
