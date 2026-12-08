# Checks

[↑ Post-processing](index.md)

Pure checks on grid + markers, no Minecraft. They run after placement. If any check fails, the step retries.

**Status: planned, not implemented yet.** Today post-processing places content but runs none of these checks and never retries.

## Reachability (simulated walk)

Generalises `rules.locks.check_access`:

1. Start a flood fill from `<`. Walls, void, lava `l`, trees `t` and **locked doors** block movement (`mccommon.grid.BLOCKED`). Deep water `w` is walkable (the player swims), but nothing is placed on it.
2. Collect every key, special item and puzzle reward in the reached area.
3. Open each lock (or gate) whose key (or puzzle) is collected. Continue the flood fill.
4. Repeat until nothing changes.

The level is valid when:

- `>` is reached;
- every `required` item from the description is reached;
- no key is only reachable through its own lock;
- every book and sign is reached.

## Per-tool checks

| Check | Why |
|---|---|
| marker on the right cell type (lock on `+`, others on walkable floor, sign next to a wall) | build would fail or look wrong |
| no two markers on the same cell, except when the tool allows it | one thing per cell |
| nothing on `<`, `>`, or on cells next to them | clean entrance and exit |
| monsters and traps at least N cells from `<` | no danger on the first step |
| boss not on the only path to a required item, unless the description asks for it | no forced fight before the goal |
| per-tool limit per level (e.g. max 4 colored locks) | from the tool's `TOOL` dict |
| sign text: max 4 lines | Minecraft sign limit |
| `behind` / `before` / `near` / `in_room` from the description | the story order holds |

## Kid-friendly checks (option, on by default)

- no lethal traps on the critical path
- spare key near the start of each key's area, or a reset that gives keys back
- every locked door has a sign or a colored frame that says which key opens it
