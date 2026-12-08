# Checks

[↑ Post-processing](index.md)

Pure checks on grid + markers, no Minecraft: `postprocess/checks.py`, `check_level(rows, markers, required, options)`. They run:

- in **post-processing**, after placement. On a problem the whole placement runs again with a derived seed (`"<seed>.1"`, `"<seed>.2"`, ...), up to `MAX_ATTEMPTS` (8) times; then `python -m postprocess` fails with the list of problems. A retry is recorded in the sidecar as `postprocess.attempt`. Hand-placed markers that break a check fail every attempt.
- in **mcexport**, as a gate before anything is written: a map that fails exits with the problems. `--no-check` exports anyway. The required ids come from the sidecar (`postprocess.required`), the safe radius from `config.json` (`postprocess.safe_radius`).

**Status:** the simulated walk and the per-tool checks marked *done* below are implemented. Kid-friendly checks are planned.

## Reachability (simulated walk)

Generalises `rules.locks.check_access` (`walk`, `check_walk`; `check_access` itself still runs for its lock and key problems):

1. Start a flood fill from `<`. Walls, void, lava `l`, trees `t` and **locked doors** block movement (`mccommon.grid.BLOCKED`). Deep water `w` is walkable (the player swims), but nothing is placed on it.
2. Collect every key source in the reached area: `key` markers, and `puzzle` markers, which give the key of their `color`. (Special items: planned.)
3. Open each lock (or gate) whose key (or puzzle) is collected. Continue the flood fill.
4. Repeat until nothing changes.

The level is valid when:

- `>` is reached;
- every `required` entry from the description that post-processing places (today: `monster`) has a marker (by `id` or `source`) and is reached;
- no key is only reachable through its own lock;
- every book and sign is reached (a block on a cell the player cannot stand on counts when a neighbour is reached).

## Per-tool checks

The cell each marker kind needs and the tool checkers (`check_access` for `colored_lock`, `check_traps` for `trap`) come from the tool registry, `postprocess/registry.py`.

| Check | Why | Status |
|---|---|---|
| marker on the right cell type: lock on `+`, key, chest, book, furnace, crafting table, monster, sign on a floor cell (not a door, not deep water), trap on `^`, exit on `>` | build would fail or look wrong | done |
| no two markers on the same cell; `decor` may share (wall and ceiling slots) | one thing per cell | done |
| nothing on `<` or `>` (but the `exit` marker on `>`) | clean entrance and exit | done (cells next to them: planned) |
| monsters at least `safe_radius` (default 10) walk cells from `<`, traps at least 3 | no danger on the first step | done |
| boss not on the only path to a required item, unless the description asks for it | no forced fight before the goal | planned (no boss tool yet) |
| per-tool limit per level (max 4 lock colors) | from the tool's `TOOL` dict | done (`check_access`) |
| sign text: max 4 lines | Minecraft sign limit | done |
| `behind` / `before` / `near` / `in_room` from the description | the story order holds | planned |

## Kid-friendly checks (option, on by default)

- no lethal traps on the critical path
- spare key near the start of each key's area, or a reset that gives keys back
- every locked door has a sign or a colored frame that says which key opens it
