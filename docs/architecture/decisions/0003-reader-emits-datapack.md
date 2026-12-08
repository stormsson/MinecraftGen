# 0003 - Map reader emits a datapack

[↑ Decisions](index.md)

**Status:** accepted

## Context

The MCP in use is bot-style (mineflayer: `place-block`, `dig-block`, `send-chat`, ...). It places blocks like a player:

- it cannot set block states such as `facing` (dispensers, observers, pistons, tripwire hooks, levers);
- it cannot fill containers (dispenser ammo, chest loot);
- commands typed in chat are limited to **256 characters**, so long `/setblock` with NBT (command blocks, loot) do not fit;
- one block or one chat command per call is slow for an 80×70 dungeon.

Traps and puzzles need all of the above. See [Traps: encoding and build](../../design/traps/encoding-and-build.md) and [Puzzles: Minecraft build notes](../../design/puzzles/minecraft-notes.md).

## Decision

The map reader writes a **datapack** into the world's `datapacks/` folder, with one function per dungeon:

```
<world>/datapacks/mcgen/
  pack.mcmeta
  data/mcgen/function/<dungeon_id>.mcfunction   # all /fill, /setblock, /item, /summon lines
  data/mcgen/function/tick.mcfunction           # optional: puzzle checks
```

The MCP only runs short commands: `/reload` and `/function mcgen:<dungeon_id>`.

- Folder is `function/` (singular) since 1.21.
- Multi-cell trap and puzzle machines may use NBT structure templates (`/place template`) from the same pack.
- Build order inside the function: shell → mechanisms with block states → contents → wiring → triggers (see the traps doc).

## Consequences

- No limit on block states, NBT or command length.
- Fast: a whole dungeon builds in a few ticks, which closes the "build speed" open point in [Target](../../minecraft/target.md).
- Reproducible: the `.mcfunction` is text, versioned next to the map, and can rebuild a level.
- Needs file access to the world folder: fine for local single player or a local server.
- Needs cheats on (single player) or op + `enable-command-block=true` on a server, for command blocks.
- The MCP role shrinks to: trigger the build, then play/test (move, read chat, check blocks).
