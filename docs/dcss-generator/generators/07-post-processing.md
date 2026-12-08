# 07 - Post-processing

[↑ Generators](index.md)

Common steps after every layout. Implement once, at the start.

- **zonify** (`zonify.lua`): flood fill of floor zones; keeps the N largest and fills the rest with wall (or links them). Avoids isolated areas.
- **Connectivity** (`_dgn_verify_connectivity`): if the level is not connected, veto and regenerate with another seed.
- **Minimum area** (`minimum_map_area.lua`): veto if there is too little floor.
- **remove_isolated_glyphs**, **widen_paths**: clean up stray pixels and widen corridors.
- **theme** (`theme.lua`): swaps generic glyphs for branch variants (stone, metal walls, trees). For us: theme = Minecraft block palette, applied by the reader.
- **Stairs**: entrance and exit at the farthest points (BFS) or from layout markers.

## Proposal

Shared Python pipeline: `generate(seed, params) → grid → zonify → validate (retry) → place_stairs → write .txt`.
