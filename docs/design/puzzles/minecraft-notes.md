# Minecraft build notes

[↑ Puzzles](index.md)

Technical notes for the reader, Java 1.21.11 (see [target](../../minecraft/target.md)).

## Game mode

- **Adventure mode** for puzzle levels: the player cannot break or place blocks, so puzzles cannot be bypassed by digging.
- Items can carry `can_break` / `can_place_on` components (since 1.20.5): a "key pickaxe" that breaks only one block type, redstone that can be placed only on one block. Set with `/give` or in chest loot.
- Survival mode is possible but every puzzle then needs indestructible walls (only bedrock / barrier work) — not practical.

## Logic: redstone vs commands

| | Redstone | Commands |
|---|---|---|
| Auto-build | hard (routing, timing, block updates) | easy: one or two blocks per check |
| Fragile | yes (neighbor blocks change it) | no |
| Visible | yes (can be part of the puzzle) | hidden |
| Use for | fixed templates: piston door, button → door | checks: lever states, items, mobs, all lights on |

Command blocks need `enable-command-block=true` (server) or cheats on (single player). Item checks use `execute if items` (1.20.5+), keys are marked with `custom_data`.

## Where puzzle logic lives

> **Decided** by [ADR 0003](../../architecture/decisions/0003-reader-emits-datapack.md): the reader writes a datapack, the MCP only runs `/reload` and `/function`. The analysis below is kept for reference.

The MCP tools seen in this setup (place block, dig, send chat) are bot-style. Placing block states and NBT (lever facing, command block text, chest loot) needs `/setblock` and `/give` **typed in chat**, which has a **256-character limit**. A command block with a long command often exceeds it.

Options:

1. **Command blocks via chat**: works only for short commands. Simple, but breaks on long checks.
2. **Data pack** written by the reader into the world's `datapacks/` folder (local play, so the reader has file access): functions for logic (`tick` function checks every puzzle), optional structure templates for puzzle rooms (`/place template`). MCP only runs `/reload` and short `/function` calls.
3. Mixed: blocks through MCP, logic in a data pack. No length limit, logic is versioned as text next to the map, easy to regenerate.

ADR 0003 went further than option 3: the datapack builds the blocks too.

## 1.21 blocks worth using

- **Copper bulb**: toggles on each pulse, comparator output when lit → lights-out, memory puzzles. Use waxed variants.
- **Crafter**: crafts by redstone pulse → recipe puzzles.
- **Vault**: configurable `key_item` and `loot_table`, one opening per player → reward chests.
- **Trial spawner**: native mob waves with loot; does not give a redstone signal, so arenas use summon + command check.
- **Target block**: redstone pulse on hit.

## Sources

- [Fabric docs: VaultConfig fields (1.21)](https://maven.fabricmc.net/docs/yarn-1.21+build.9/net/minecraft/block/vault/VaultConfig.html)
- [Java 1.20.5 release notes (item components)](https://www.minecraft.net/article/minecraft-java-edition-1-20-5)
- [Chat length 256 characters](https://feedback.minecraft.net/hc/en-us/community/posts/360073790032-Bigger-character-limit-in-chat)
- [Copper bulb behavior](https://sportskeeda.com/minecraft/how-copper-bulb-work-minecraft)
- [can_place_on for puzzle logic](https://gamever.io/knowledge-base/minecraft-commands-guide-how-to-use-can_place_on-for-puzzle-quest-logic)
