# Generation and placement

[↑ Puzzles](index.md)

How a generator could place puzzles in a level and how the reader turns them into blocks. Builds on [map format](../../dcss-generator/map-format.md) and [prefabs](../../dcss-generator/generators/06-vaults-prefabs.md).

## Split of responsibilities

| Step | Who | What |
|---|---|---|
| Layout | existing generators | rooms, corridors, caves |
| Puzzle plan | new *puzzle pass* (post-processing) | which puzzles, where, which solution, what each one opens |
| Map file | puzzle pass | marker letters in the grid + entries in the sidecar JSON |
| Build | reader | one **build recipe** per puzzle `kind`: blocks, clue, logic, reward |

The generator never deals with redstone or commands. It only writes *kind + parameters + links*.

## Encoding in the map

Uses the already proposed free `A`-`Z` markers and the `name.json` sidecar.

- **Same letter on several cells = one group** (e.g. 4 lever cells), ordered row by row.
- A marker on a floor cell next to a wall means "mount on that wall" (levers, buttons, frames).
- Links between elements are by `id`: a puzzle `opens` a gate or `gives` a key.

```
#########
#..A.A..#      A = levers of puzzle p1 (two cells, same group)
#.......#
###B#####      B = gate g1 (iron door)
#...K...#      K = key k1 in a chest
###L#####      L = lock door, needs k1
```

```json
{
  "markers": {
    "A": {"type": "puzzle", "id": "p1", "kind": "lever_combo",
          "params": {"solution": [1, 0]}, "clue": "wool_above", "opens": "g1"},
    "B": {"type": "gate", "id": "g1"},
    "K": {"type": "key", "id": "k1", "color": "red", "container": "chest"},
    "L": {"type": "lock", "id": "l1", "key": "k1"}
  }
}
```

Limit: 26 letters per level. If a level needs more, move to per-cell coordinates in the JSON (`"cells": [[x, y], ...]`).

Bigger puzzles (lights-out, arena, parkour) are better as **puzzle-room prefabs**: an ASCII stamp (7x7 to 11x11) with local markers and `@` attach points, placed by the prefab placer. Parkour needs heights: use the planned `name.height.txt`.

## Placement algorithm (lock-and-key)

Based on the classic "keys before locks" approach (Dormans, mission/space graphs), simplified:

1. Build the room graph from the grid (flood fill; doors = edges).
2. Find the **critical path** from `<` to `>`.
3. Pick a door on the critical path that is a **cut edge** (no other way around). It becomes a lock or a puzzle gate.
4. Split the graph at that door. The key (or the puzzle that opens the gate) goes in the **start side**, preferably in a dead-end room far from the lock (more exploring).
5. Repeat for more locks, working **from the exit backward**, so each new key is reachable with the keys already placed.
6. **Verify**: simulate the player (flood fill from `<`, pick up reachable keys, open matching locks, repeat). The level is valid if `>` is reached. Reject and retry the seed otherwise.

If a layout has no cut edge on the critical path (cave levels, loops), close the loop by turning a door into a wall, or put the gate in front of the exit room.

## Parameters and difficulty

- Every puzzle `kind` exposes a difficulty knob (levers N, lights-out presses, parkour gap, arena mob count).
- Per level: a budget (e.g. 1 puzzle + 1 key on level 1, growing with depth), like DCSS depth ranges for vaults.
- Solutions are chosen by the generator from the seed, so a level is reproducible.
- Solvability checks are cheap per kind: lights-out is built by random presses from the solved state; parkour checks gap/height against max jump; lever combo always solvable.

## Kid-friendly rules (design constraints)

- No soft-locks: keys are not consumed unless unique to one lock; every puzzle has a **reset** button; a lost key can be re-given (spare key chest or command).
- Soft failure only: wrong answer = reset or teleport to start, no death.
- Visual clues over text (colors, wool, arrows); short sign text in the kid's language.
- Checkpoint (`/spawnpoint`) before hard parts.
- Reward at the end of each chain (chest or vault).
