# Puzzles

[↑ Design](../index.md)

Research on dungeon puzzles that can be built in **vanilla Minecraft Java 1.21.11** and generated automatically from our map files. Research only: no generator code yet.

## Documents

- [Catalog](catalog.md): puzzle types, how they work in game, complexity, kid fit.
- [Generation and placement](generation.md): how a generator places puzzles in a map (glyphs, sidecar JSON, lock-and-key graph, solvability).
- [Minecraft build notes](minecraft-notes.md): commands, Adventure mode, command blocks vs data pack, MCP limits.
- [Locks and keys](../locks/index.md): detailed study of key-doors and locked chests.
- [Redstone puzzles plan](redstone-plan.md): lights-out, Simon and switchboard as key sources for colored doors; in-game test results.

## Summary

- Almost every classic puzzle is doable in vanilla. The hard part is not the mechanic, it is **auto-building the logic**: free redstone wiring is hard to route by code. Put puzzle logic in **commands** (command blocks or a data pack), keep the visible part simple.
- Puzzles fit the existing plan as **prefabs** ([06 - Vaults and prefabs](../../dcss-generator/generators/06-vaults-prefabs.md)): the generator chooses *where* and *with which parameters/solution*; the reader owns one build recipe per puzzle type.
- **Lock-and-key** (key in one area, door on the critical path) is the backbone: cheap, kid-friendly, and it gives every other puzzle a reason to exist (a solved puzzle opens a door or drops a key).
- Play puzzle levels in **Adventure mode**, otherwise the player digs around any puzzle.
- Long commands do not fit in chat (256 chars). So logic lives in a **data pack**, decided by [ADR 0003](../../architecture/decisions/0003-reader-emits-datapack.md) (see [build notes](minecraft-notes.md#where-puzzle-logic-lives)).

## Suggested first set

| Phase | Puzzles | Why |
|---|---|---|
| 1 | Key-door, hidden door, parkour, target block, lever combo | Few blocks, short commands, easy to verify |
| 2 | Lights-out (copper bulbs), item-frame dial, mob arena, pressure-plate path | Need a small logic layer and parameters |
| 3 | Note-block tuning, crafter recipe, redstone repair, riddles | Need more content (text, recipes) or more testing |
