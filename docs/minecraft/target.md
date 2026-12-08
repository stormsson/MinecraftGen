# Target

[↑ Minecraft](index.md)

| Item | Value |
|---|---|
| Edition | Java |
| Version | 1.21.11 (what the player runs; text components use 1.21.5+ SNBT syntax) |
| Data pack format | 94.1 (`min_format` = `max_format` = `[94, 1]` in pack.mcmeta) |
| In-world building | a generated datapack; the MCP only runs `/reload` and `/function` ([ADR 0003](../architecture/decisions/0003-reader-emits-datapack.md)) |

## Open points

- Practical limits: max dungeon size. Build speed is closed by ADR 0003 (parts of `fill`/`setblock` lines, one per tick).
