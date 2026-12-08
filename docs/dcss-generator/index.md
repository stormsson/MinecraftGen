# DCSS generator

Analysis of the map generators of [Dungeon Crawl Stone Soup](https://github.com/crawl/crawl) (DCSS), and a plan to port simplified versions to Python for Minecraft Java dungeons.

Source reference: `crawl/crawl`, commit `827133e` (Dec 7, 2026).

[↑ Index](../index.md)

## Subfolders

- [Generators](generators/index.md): one page per generator family

## Documents

- [Overview](overview.md): how DCSS builds a level (pipeline, concepts, key files)
- [Catalog](catalog.md): all layouts, family, algorithm, port difficulty
- [Roadmap](roadmap.md): proposed implementation order
- [Implementation](implementation.md): `mcgen` package, CLI, tests, status
- [Prefabs](prefabs.md): prefab file format, markers, how to add a room
- [Map format](map-format.md): use of the ASCII format ([ADR 0002](../architecture/decisions/0002-map-format-ascii.md)) and proposed extensions
