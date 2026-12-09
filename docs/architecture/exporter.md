# Map exporter (reader)

[↑ Architecture](index.md)

Package `mcexport/`. Reads a map `.txt` ([ADR 0002](decisions/0002-map-format-ascii.md)) and writes a vanilla datapack ([ADR 0003](decisions/0003-reader-emits-datapack.md)). Pure stdlib, no dependency on `mcgen/`. It uses the [rules](../rules/index.md) in `rules/` and the shared helpers in `mccommon/`. How to use it: [Export a map to Minecraft](../guides/export-to-minecraft.md).

## Flow

```
map .txt (+ .json, .height.txt) -> mapread -> voxels (palette) -> mesh (boxes) -> datapack (.mcfunction)
```

| Module | Job |
|---|---|
| `mapread.py` | Re-exports `mccommon.mapread`: grid + optional sidecars, pads short rows, rejects tabs; `map_info` (generator and seed). Shared with post-processing. |
| `palette.py` | Glyph → block mapping, by `kind`. Default palette + override from `config.json`. |
| `voxels.py` | Map → 3D voxels in 7 build phases (see [Build order](#build-order)). Picks the anchor. |
| `mesh.py` | Greedy merge of equal voxels into boxes, volume ≤ `fill_limit`. |
| `datapack.py` | Boxes → `fill`/`setblock`, split into parts, function chain, `pack.mcmeta`. |
| `manifest.py` | `mcgen_manifest.json`: one entry per dungeon of the pack, overlap check, `--list` lines (see [Manifest](#manifest)). |
| `config.py` | Re-exports `mccommon.config`: `config.json` lookup, world folder → datapack folder. |

## Geometry

- Map column → +X (east), map row → +Z (south). North is the top of the map.
- **Scale** (`export.scale`, default 2): each map cell is built as `scale`×`scale` blocks, so a 1-cell corridor is 2 blocks wide. Generators and maps stay at 1 cell per glyph; the exporter scales the grid (and the height grid) before building. Walls are `scale` blocks thick. Markers (`C M B A F`) are built once, in the top-left block of their cell; `<` and `>` fill the whole cell. A door cell becomes a row of leaves across the passage plus 1 block of floor behind it: with scale 2, a double door with opposite hinges that opens from the middle. Trap rules keep working in cells. Sidecar JSON coordinates stay in cells: multiply by `scale` for blocks. `scale: 1` gives the old 1 cell = 1 block build. Cost: about 3× the commands (an 80×70 map: 11k to 44k commands, 6 to 22 parts, one per tick).
- **Placement** `fixed`: the anchor cell's north-west block is at `export.origin` `[x, z]` (world coordinates), on the ground there. The build function remembers where the player stands (home marker, its chunk kept loaded), teleports the player high above the spot (slow falling, never into a wall), waits 10 ticks for the chunks, puts the player on the ground (`positioned over motion_blocking_no_leaves`), then builds as with `feet`. Reset teleports back home. `[x, y, z]` is accepted, `y` ignored. Used so the [dungeon map](../post-processing/start-room.md#dungeon-map) can show the player.
- **Placement** `front` (default): the whole dungeon is built 10 blocks (`FRONT_GAP`, fixed) in front of the player, centred on the facing axis (N/S/E/W from yaw). The map is not rotated: map north stays world north. `feet`: the anchor cell is built at the player's feet, so the player starts inside.
- The **anchor** cell (default the entrance `<`, or `center`, `corner`) sets the floor level: its floor block is at `~-1`, i.e. level with the player's feet. With `feet` it also sets the position.
- Per cell, with `H = interior_height` (default 3) and the floor at `y0`:

| Kind | Glyphs (default) | Column |
|---|---|---|
| `void` | ` ` | nothing: terrain stays |
| `wall` | `#` | wall block from the foundation up to the ceiling row of its highest neighbour |
| `floor` | `. , < > ^` | foundation, floor at `y0`, air `y0+1..y0+H`, ceiling at `y0+H+1` (air if none) |
| `door` | `+` | floor, door lower/upper half, lintel up to the ceiling row |
| `liquid` | `~ w l` | bed, liquid from `y0` down `depth` blocks (1, 3, 2), air, ceiling |
| `feature` | `t` | floor, air, then `place feature minecraft:oak` |
| `object` | `C M B A F` | floor (can be a spawner), optional `block` on it, optional `summon` entity on it |

Markers (ADR 0002, step 8 prefabs), defaults:

| Glyph | Built as |
|---|---|
| `C` chest | chest with loot table `minecraft:chests/simple_dungeon` |
| `M` monster | zombie spawner as the floor block: the cell stays walkable |
| `B` boss | crying obsidian floor + one persistent vindicator (a new one each time the function runs) |
| `A` altar | chiseled stone bricks + enchanting table |
| `F` fountain | full water cauldron |

- **Foundation**: every non-void column gets solid blocks below its floor, as deep as the deepest liquid, down to the lowest neighbouring floor. This closes the basins.
- **Liquids** next to void or the map edge get a foundation column on that side, so they cannot flow out.
- **Ceiling `auto`** (`< > ^`, liquids, trees): copies the nearest cell with a fixed ceiling. A pool in a cave gets a roof, a river in a city gets open sky, `<` in a forest gets no roof.
- **Lights**: a ceiling block becomes glowstone when no other light is within `spacing - 1` cells (default 6). Outdoor cells get no light.
- **Fill light** (`palette.fill_light`, default `{level: 15, spacing: 1}`, `null` disables): invisible `minecraft:light` blocks at head height under a ceiling, at most `spacing` blocks apart (same rule as the lights). Ceiling glowstone alone gives 8-11 at the feet. Spacing 1 (a light over every floor column) gives 14 at the feet almost everywhere; spacing 4 gave 11-13, and Minecraft draws level 12 at about half the brightness of 15, so dungeons looked dark (in-game report, December 2026). A full layer also merges into fewer `fill` commands than a sparse grid. Its role is `air`, so a rule may build over it.
- **Doors** face east-west or north-south from the walls around them (in the unscaled map). Lower halves are placed before upper halves.
- **Heights**: with `name.height.txt`, each cell's floor moves up by its digit, relative to the anchor. Walls and foundations stretch to cover the neighbours. Steps over 1 block need stairs from the generator.
- Unknown glyphs (free `A`-`Z` markers) are built as `palette.unknown` (default `.`) with a warning. `^` is plain floor; the [traps](../rules/traps.md) rule builds the trap from its marker.

## Build order

1. Shell: foundation, walls, floors, air, ceilings, lights (bottom-up).
2. Liquids.
3. Objects (chests, altars).
4. Doors.
5. Features (trees).
6. Fixups: trap plates and tripwire strings, stilt blocks put back under trees.
7. Summons (boss).

## Functions

For dungeon `<id>` (map file name, lower case, `[a-z0-9_]`), in `data/mcgen/function/`:

| Function | Does |
|---|---|
| `<id>` | Entry. Runs `<id>/start` as `export.player` (default `@s`, whoever runs it; set a name so the MCP bot builds in front of another player). |
| `<id>/go`, `<id>/arrive` | Placement `fixed` only: home marker, teleport above `export.origin`; 10 ticks later onto the ground there, then `start`. |
| `<id>/start` | Summons the origin marker (block-aligned; with `front`, one line per facing picks the spot), `forceload add` over the bounding box, schedules `wait`. |
| `<id>/wait` | Every 5 ticks, checks `execute if loaded` on a 16-block grid over the box. Gives up after ~30 s (`fail`). When loaded, runs `rules/check`; a non-zero `#<id>.fail mcgen` score calls `abort` instead of building. |
| `<id>/rules/start`, `check`, `built`, `reset` | Lines from the enabled [rules](../rules/index.md): `start` from `<id>/start` (as the player), `check` from `wait` (at the origin, before any block), `built` from `done` only (at the origin; `fail` does not run it), `reset` from `clear`. |
| `<id>/abort` | A check failed: runs `rules/reset` (removes the plate), `forceload remove`, kills the markers, nothing is built. |
| `<id>/build_N` | Runs `part_N` at the marker, schedules `build_N+1` one tick later. |
| `<id>/part_N` | The `fill`/`setblock`/`place` lines, relative (`~`) to the marker. |
| `<id>/done`, `<id>/fail` | `done` runs `rules/built`. Both run `forceload remove` and write a message in chat. The origin marker stays (reset needs it). |
| `<id>/reset` | Teleports the player back to where they stood (home marker, same facing), forceloads, schedules `clear`. |
| `<id>/clear`, `clear_blocks` | Fills the build box: air from feet level up, `export.ground` layers below (default superflat). Runs `rules/reset`, removes markers. |
| `reset` (no id) | Resets every dungeon of the pack whose origin marker still exists. |

Why a marker: scheduled functions run at world spawn, so the build position must be stored somewhere. Why wait: newly forceloaded chunks are not loaded in the same tick, and `fill` fails on unloaded blocks.

## Limits handled

| Limit | Value | How |
|---|---|---|
| `fill` volume (`commandModificationBlockLimit`) | 32768 | boxes capped at `fill_limit` |
| Commands per function run (`maxCommandChainLength`) | 65536 | parts of ≤ `max_commands_per_part` (2000), one per tick |
| Tick lag | | parts also capped at `max_blocks_per_part` (131072) |
| `forceload` area | 256 chunks | tiles of 240×240 blocks |

An 80×70 map gives ~3.5k to 12k commands (2 to 6 parts) at scale 1, ~11k to 44k (6 to 22 parts) at scale 2.

## Manifest

`mcexport/manifest.py` keeps `mcgen_manifest.json` at the pack root (next to `pack.mcmeta`, outside `data/`, so Minecraft ignores it). `write_datapack` puts the exported dungeons' entries in it and keeps the others, as it does with their functions. `--list` reads it, `--prune` removes entries and functions and rewrites `mcgen:reset`.

```json
{"format": 1, "dungeons": [
  {"id": "room", "placement": "fixed", "origin": [100, 200], "size": [7, 9, 4],
   "box": {"x": [99, 105], "z": [199, 202], "y_rel": [-4, 4]},
   "source": "E:/maps/room.txt", "source_sha256": "...", "exported_at": "2026-12-08T10:00:00Z", "scale": 1}
]}
```

| Field | Meaning |
|---|---|
| `placement` | `front`, `feet` or `fixed` |
| `origin` | `export.origin` `[x, z]` with `fixed`, else `null` |
| `size` | build size in blocks, x y z |
| `box` | `fixed` only, else `null`: the area the build and its reset touch (reset clears 3 blocks around trees), world `x` and `z` ranges; `y_rel` is relative to the anchor's feet level, i.e. the ground at the origin, found only in game |
| `source`, `source_sha256` | absolute map path; sha256 over the `.txt`, then the `.json` and `.height.txt` sidecars when present, each prefixed by `\0<file name>\0` |
| `exported_at`, `scale` | UTC time of the export, `export.scale` |

The overlap warning compares the `box` of each new `fixed` entry with the other new ones and with the manifest entries of other ids, on x and z only.

## pack.mcmeta

Pinned to Minecraft Java 1.21.11: `min_format` and `max_format` are both `[94, 1]` (`export.pack_format`). Other game versions refuse the pack. No `pack_format` or `supported_formats` fields: games from 1.21.9 on read only the range.

## Not yet

- Rotating the map so the entrance faces the player.
- Lights on outdoor cells: mobs can spawn there at night.
