# Overview

[↑ Vision](index.md)

## Goal

Generate adventures for **Minecraft Java Edition**. The generator does not write to the world directly: it produces a set of data (maps, structures, metadata). The map reader turns it into a **datapack**, which builds the adventure in game. An **MCP** (Minecraft MCP server) only runs `/reload` and `/function` ([ADR 0003](../architecture/decisions/0003-reader-emits-datapack.md)).

## First module: dungeon generators

Gradually replicate, in simplified form, the map generators of the open source roguelike [Dungeon Crawl Stone Soup](https://github.com/crawl/crawl) (structures, caves, ancient dungeons, etc.) to produce varied dungeons in Minecraft. Details in [DCSS generator](../dcss-generator/index.md).

## Principles

- Generation and building are separate: the map is a file on disk, independent of Minecraft and the MCP.
- Incremental delivery: one generator at a time, simplest first.
- Simplest option wins when in doubt, to speed up delivery.
- All documentation is in English.

## Open points

- Adventure elements beyond the map (quests, NPCs, loot, story).
