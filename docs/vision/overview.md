# Overview

[↑ Vision](index.md)

## Goal

Generate adventures for **Minecraft Java Edition**. The generator does not write to the world directly: it produces a set of data (maps, structures, metadata) that is passed to an **MCP** (Minecraft MCP server), which builds the adventure in game.

## First module: dungeon generators

Gradually replicate, in simplified form, the map generators of the open source roguelike [Dungeon Crawl Stone Soup](https://github.com/crawl/crawl) (structures, caves, ancient dungeons, etc.) to produce varied dungeons in Minecraft. Details in [DCSS generator](../dcss-generator/index.md).

## Principles

- Generation and building are separate: the map is a file on disk, independent of the MCP.
- Incremental delivery: one generator at a time, simplest first.
- Simplest option wins when in doubt, to speed up delivery.
- All documentation is in English.

## Open points

- Adventure elements beyond the map (quests, NPCs, loot, story).
