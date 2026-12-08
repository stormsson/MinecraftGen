# Tasks

[↑ Index](index.md)

Project-level task list. Generator steps are tracked in the [DCSS generator roadmap](dcss-generator/roadmap.md) and [implementation status](dcss-generator/implementation.md#status).

| # | Task | Status | Refs |
|---|---|---|---|
| 1 | Build map reader → datapack exporter: read `.txt` (+ sidecar JSON), write `datapacks/mcgen` with one `.mcfunction` per dungeon, build via MCP with `/function` | done (`mcexport`, needs an in-game test) | [ADR 0003](architecture/decisions/0003-reader-emits-datapack.md), [pipeline](architecture/pipeline.md) |
| 2 | Define cell → block mapping (walls, floor, ceiling, doors, stairs) | done (default palette, configurable) | [exporter](architecture/exporter.md#geometry) |
| 3 | First adventure content: traps (`^`) and puzzles in the sidecar JSON, built by the exporter | todo | [traps](design/traps/index.md), [puzzles](design/puzzles/index.md) |
