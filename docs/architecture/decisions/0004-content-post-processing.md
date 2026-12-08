# 0004 - Content post-processing step

[↑ Decisions](index.md)

**Status:** accepted

## Context

Generators make the geometry. Rules build things in Minecraft. Nothing decides *what* goes in a dungeon (locked doors and keys, monsters, items, special items, books, signs) or *where*. That content comes from an adventure description written elsewhere, and it must fit any generated map.

## Decision

Add a **post-processing step** between the generator and the exporter:

```
generator --> .txt + .json --> post-processing (+ adventure description) --> .txt + enriched .json --> exporter
```

- It uses **tools** ([tool contract](../../rules/tools.md)): it chooses cells and parameters, and rules build them.
- Output is the sidecar JSON `markers` list only. The `.txt` grid is not changed.
- Every result passes reachability and solvability checks, or the step retries and then fails. (Planned: not implemented yet.)
- The adventure description has no coordinates.

Details: [Post-processing](../../post-processing/index.md).

## Consequences

- Generators stay content-agnostic; the exporter stays tool-agnostic.
- One map can host different adventures; one adventure can run on different maps.
- Every content type needs both a rule (how) and a placement entry (where).
- The adventure description is YAML validated by a JSON Schema: [adventure description](../../post-processing/adventure-description.md).
