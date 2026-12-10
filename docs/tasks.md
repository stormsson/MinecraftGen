# Tasks

[↑ Index](index.md)

Project-level task list. Generator steps are tracked in the [DCSS generator roadmap](dcss-generator/roadmap.md) and [implementation status](dcss-generator/implementation.md#status).

| # | Task | Status | Refs |
|---|---|---|---|
| 1 | Build map reader → datapack exporter: read `.txt` (+ sidecar JSON), write `datapacks/mcgen` with one `.mcfunction` per dungeon, build via MCP with `/function` | done (`mcexport`, needs an in-game test) | [ADR 0003](architecture/decisions/0003-reader-emits-datapack.md), [pipeline](architecture/pipeline.md) |
| 2 | Define cell → block mapping (walls, floor, ceiling, doors, stairs) | done (default palette, configurable) | [exporter](architecture/exporter.md#geometry) |
| 3 | First adventure content: traps (`^`) and puzzles in the sidecar JSON, built by the exporter | partial: [traps rule](rules/traps.md) and the trap test dungeon done; puzzles todo | [traps](design/traps/index.md), [puzzles](design/puzzles/index.md) |
| 4 | Decide the adventure description format | done: YAML + JSON Schema | [adventure description](post-processing/adventure-description.md) |
| 5 | Adventure description: JSON Schema, loader with cross-checks, sample, tests | done (`postprocess.load_description`) | [adventure description](post-processing/adventure-description.md) |
| 6 | Implement post-processing: map analysis, placement, checks, sidecar output | partial: description loader, [first room](post-processing/start-room.md), [monsters](post-processing/monsters.md), dungeon map, [exit and forge room](post-processing/special-rooms.md) done. [checks](post-processing/checks.md) with seed retries (and the mcexport gate) done. Tool registry (`postprocess/registry.py`) done. [Locks and keys placement](post-processing/locks.md) done. [Items, books, loot and bosses](post-processing/items.md) done. Not done: signs | [post-processing](post-processing/index.md), [ADR 0004](architecture/decisions/0004-content-post-processing.md) |
| 7 | Sidecar JSON schema: one shape per marker kind, `sidecar_version`, validated by postprocess (write) and mcexport (read) | done (`mccommon/schema/sidecar.schema.json`) | [map format](dcss-generator/map-format.md#schema-and-validation) |
| 8 | Stale builds: pack manifest (`mcgen_manifest.json`), `mcexport --list`, `--prune ID`, overlap warning for fixed builds | done (`mcexport/manifest.py`) | [export guide](guides/export-to-minecraft.md) |
| 9 | One-command build: `map:` block in the adventure description, `python -m mcgen.build` (generate, post-process, check, export), console scripts; `--search N` for a map seed that places every entry | done (`mcgen/build.py`) | [export guide](guides/export-to-minecraft.md#one-command-build), [adventure description](post-processing/adventure-description.md#map-block-the-one-command-build) |
