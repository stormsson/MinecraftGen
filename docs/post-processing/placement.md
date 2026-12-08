# Placement

[↑ Post-processing](index.md)

How the step turns "what" (description) into "where" (cells). Proposal.

## Steps

1. **Load** grid, sidecar JSON, description, tool catalog.
2. **Analyse the map** once: walkable cells, zones, room graph, critical path, distances from `<`, dead ends, cut edges, prefab rooms by tag. See [Inputs](inputs.md#what-the-step-derives-from-the-map).
3. **Expand the description** into a list of requests, each with a tool, parameters and constraints ("red key before the red door", "boss in the last room", "diary near the start").
4. **Order requests**: structure first, then content.
   1. locks and keys, puzzles and gates (they shape progress)
   2. boss and special items (they sit at the end of a chain)
   3. monsters, items, traps
   4. books and signs (often placed *near* something already placed)
   5. [decoration](decoration/index.md), last, so it avoids every cell used above
5. **Place each request**: list candidate cells (anchors first, then free floor), filter by the tool's grid check and constraints, pick with the tool's own seeded stream (`postprocess.rng.tool_rng(seed, tool)`).
6. **Check** the whole result ([Checks](checks.md)). On failure: retry from step 5 with a derived seed, up to N times. Then fail with the list of problems.
7. **Write** the markers into the sidecar JSON ([Output](output.md)).

Locks follow the "keys before locks" algorithm in [Puzzles: generation](../design/puzzles/generation.md#placement-algorithm-lock-and-key), implemented in [Locks and keys](locks.md).

## Constraint vocabulary

Small, shared by all tools, so the description can use it. The list (`near`, `behind`, `before`, `in_room`, `path`, `distance`) is in [Adventure description: content entries](adventure-description.md#content-entries).

## Requests the map cannot satisfy

Example: three locks requested, but the map has only one cut edge. The step does not fail silently. It either skips the request with a warning (optional content) or fails (required content). The description marks each item as required or optional.
