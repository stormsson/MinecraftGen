# Traps

[↑ Design](../index.md)

Can a generated dungeon contain traps in vanilla Minecraft Java 1.21.x? **Yes.** Every classic trap (dart, pit, falling block, flood, ambush) can be built with vanilla blocks or command blocks, and most need only 2-4 blocks. The hard part is not Minecraft, it is **building them through the MCP** (block orientation, container contents, build order). See [Encoding and build](encoding-and-build.md).

## Documents

- [Catalog](catalog.md): trap types, mechanism, footprint, complexity, kid-friendliness
- [Encoding and build](encoding-and-build.md): how a map file describes traps, automatic placement rules, how the reader builds them

## Summary

| Question | Answer |
|---|---|
| Feasible in vanilla? | Yes, no mods needed. |
| Simplest trigger | Pressure plate with the mechanism directly next to it: no wiring. |
| Most flexible effect | Command block (teleport, effect, summon, title). Works in single player with cheats on. |
| Map encoding | `^` = trap cell (same glyph as DCSS). Details in the sidecar JSON, defaults chosen by the reader. |
| Main blocker | The current MCP `place-block` cannot set facing or fill dispensers. Build traps with commands (`/setblock` via chat, or a generated `.mcfunction`). |
| Kid-friendly default | Non-lethal effects: knockback, water push, slowness, teleport back to a checkpoint, weak mob ambush. |

## Recommended first set

Start with three traps, all one cell on the map, no wiring:

1. **Dart plate**: hidden pressure plate + dispenser in the adjacent wall. Ammo is a parameter: wind charges or snowballs (kid), arrows (hard).
2. **Tripwire**: string across a 1-wide corridor, hooks in both walls, dispenser at the end. Same ammo choice.
3. **Checkpoint trap**: pressure plate on a command block that teleports the player back to the room entrance and shows a title. Zero damage, infinite reuse.

Pits, falling blocks and crushers are multi-cell: do them later as prefabs ([roadmap step 8](../../dcss-generator/roadmap.md)).

## Open points

- Decide how the reader builds blocks with state (chat commands vs datapack); probably a new ADR.
- Danger budget per level and per difficulty (see [Encoding and build](encoding-and-build.md#placement-rules)).
- Check the exact gamerule names in the target 1.21.x version (some were renamed in late 1.21 releases).
