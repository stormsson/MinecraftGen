# Post-processing (adventure content)

[↑ Index](../index.md)

The step after map generation and before export. It takes a generated map plus an **adventure description** written elsewhere, and partially configures what is inside the dungeon: locked doors and their keys, monsters, items, special items, books and signs with text.

```
[Map generator] --> map .txt (+ JSON) --> [Post-processing] --> map .txt + enriched JSON --> [Exporter] --> datapack
                                               ^
                              adventure description (written elsewhere)
```

Code: package `postprocess/`. Done so far: the [adventure description](adventure-description.md) schema and loader, [first room](start-room.md), [monster placement](monsters.md), [special rooms](special-rooms.md) (exit, forge) and [decoration](decoration/index.md) (`python -m postprocess MAP.txt ADVENTURE.yaml`). Other tools and the checks are still docs only. Decision: [ADR 0004](../architecture/decisions/0004-content-post-processing.md).

Not to be confused with geometry clean-up (zonify, connectivity, stairs) in [DCSS generator / 07 - Post-processing](../dcss-generator/generators/07-post-processing.md). That runs inside the generator. This step runs on a finished, valid map.

## Principles

- **Tools, not hard-coding.** Each content type is a [tool](../rules/tools.md). Post-processing decides *where* and *with which parameters*; a rule in `rules/` decides *how* it is built. The two sides share one contract: the `markers` list in the sidecar JSON.
- **The grid is not changed.** Post-processing writes only to the sidecar JSON. The `.txt` stays the generator's output, so the same map can be dressed with different adventures.
- **The description says what, the map says where.** The adventure description names things (a red key, a goblin boss, a diary page). Post-processing finds cells for them on this map.
- **Always solvable.** Every result passes the [checks](checks.md). Otherwise the step retries with a derived seed or fails with a clear message. mcexport runs the checks again before writing (`--no-check` to skip).
- **Seeded.** Same map + same description + same seed = same result. Each tool draws from its own stream, `random.Random(f"{seed}:{tool}")` (`postprocess/rng.py`: `start_room`, `monsters`, `forge`; decoration one per zone), so adding or changing one tool never moves what another placed. Since December 2026 the first room and the monsters no longer share one generator: for the same seed they land on other cells than before.

## Documents

- [Inputs](inputs.md): map, sidecar JSON, adventure description, seed and options
- [Tool catalog](tools.md): the tools this step can use, their markers, parameters and status
- [Placement](placement.md): how the step reads the map and chooses cells
- [Output](output.md): sidecar JSON markers written by this step
- [Checks](checks.md): reachability and solvability checks
- [Adventure description](adventure-description.md): YAML + JSON Schema, what it must contain, example
- [Authoring guide](authoring-guide.md): self-contained guide (pasteable as an LLM prompt) to turn a story into a valid adventure YAML
- [Locks and keys](locks.md): `colored_lock` entries become locked doors and keys (gates on the critical path, keys on the start side), puzzle key-source hook
- [Monster placement](monsters.md): first placement tool, CLI; bosses; phases (`behind` / `before` a lock)
- [Items, books and loot](items.md): `item`, `special_item`, `book` entries and the `loot` filler
- [First room](start-room.md): intro book on a lectern and the starting kit in a chest
- [Special rooms](special-rooms.md): the exit (victory, back to the start), the forge room, custom treasures (materials box)
- [Decoration](decoration/index.md): seeded decorative items, one editable ruleset per room type
