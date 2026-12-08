# 03 - Mazes

[↑ Generators](index.md)

The old *Labyrinth* portal no longer exists in DCSS. Today mazes are:

- `dig_maze` in `layout_roguey`: recursive backtracker on a step-2 grid.
- `layout_grid_maze` (`layout_grids.des`): grid maze from the `hyper` engine.
- `layout_vaults_maze`, `maze_snakey`, `maze_bifur` (`v_layouts.lua`): a seed room, then rooms attached to each other. A *veto* function on the attach direction shapes it: `snakey` alternates vertical and horizontal every 1-2 rooms; `bifur` goes straight for 2-3 rooms then spreads.

## Proposed simplified version

1. Backtracker on a cell grid (thin walls between cells) → render at step 2.
2. Cheap variants: remove K walls to create loops ("imperfect" maze), rooms placed before the maze ("rooms and mazes" style).
3. Later: hypervault-style room maze, after vaults (page 06).

## Implemented

`mcgen/generators/maze.py`: steps 1 and 2 above. The DCSS `layout_grid_maze` itself is built on `omnigrid` (BSP), so it comes with step 5.

## Minecraft notes

Walls at least 3 blocks high so players cannot see over; ceiling or barrier blocks to prevent shortcuts. Hedge maze (`oak_leaves`, persistent) for an outdoor variant.
