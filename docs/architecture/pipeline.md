# Generation pipeline

[↑ Architecture](index.md)

```
[Map generator] --> map file on disk --> [Map reader] --> MCP --> Minecraft world
```

1. **Generator**: creates a map (dungeon, cave, structure) and saves it to disk.
2. **Map file**: intermediate representation, independent of Minecraft. Format: ASCII grid, see [0002](decisions/0002-map-format-ascii.md).
3. **Reader**: reads the file and translates it into MCP operations.
4. **MCP**: builds the result in the world.

Benefits: generators are testable without Minecraft; the file can be inspected, versioned and regenerated from the same seed.

## Related decisions

- [0001 - Python for intermediate artifacts](decisions/0001-python-intermediate.md)
- [0002 - Map format: ASCII grid](decisions/0002-map-format-ascii.md)

## Open points

- Mapping of cells to Minecraft blocks.
