# Generation pipeline

[↑ Architecture](index.md)

```
[Map generator] --> map .txt (+ JSON) --> [Map reader] --> datapack (.mcfunction) --> MCP: /function --> Minecraft world
```

1. **Generator**: creates a map (dungeon, cave, structure) and saves it to disk.
2. **Map file**: intermediate representation, independent of Minecraft. Format: ASCII grid, see [0002](decisions/0002-map-format-ascii.md).
3. **Reader** (`mcexport`): reads the file and writes a datapack with one `.mcfunction` per dungeon, see [0003](decisions/0003-reader-emits-datapack.md) and [Map exporter](exporter.md).
4. **MCP**: runs `/reload` and `/function mcgen:<dungeon_id>`, then plays/tests in the world.

Benefits: generators are testable without Minecraft; the file can be inspected, versioned and regenerated from the same seed.

## Related decisions

- [0001 - Python for intermediate artifacts](decisions/0001-python-intermediate.md)
- [0002 - Map format: ASCII grid](decisions/0002-map-format-ascii.md)
- [0003 - Map reader emits a datapack](decisions/0003-reader-emits-datapack.md)

## Open points

- None. Cell → block mapping: see [Map exporter](exporter.md#geometry).
