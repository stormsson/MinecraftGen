# 05 - Nature

[↑ Generators](index.md)

## Island heightmaps (`dgn-height.cc`, `dgn-swamp.cc`, `dgn-shoals.cc`)

- `dgn_island_centred_at`: adds height "blots" around a centre (random points within a radius).
- **Swamp**: initial heightmap -19, grid of blots every 4 cells with jitter, then thresholds: high → shallow water, middle → floor, low → shallow water, very low → mangroves. Mangrove border.
- **Shoals**: islands, cliffs, smoothing (`dgn_smooth_heights`), deep water at the edges, clustered flora. Among the most complex.

## Forest (`layout_twisted_forest`)

Worley-diff for trees, distorted simplex for streams, optional lakes; floor stays where the function is below threshold.

## Rivers and lakes (`_build_river`, `_build_lake`)

River: a path across the map with variable width. Lake: a blob with an irregular edge. Used as *extras* on top of other layouts.

## Implemented (step 6)

`mcgen/extras.py`: rivers, lakes, pools, `add_pools`; used by `basic` and `cave_pools`. Step 7: `forest` and `swamp` (`mcgen/generators/natural.py`). Shoals (cliffs, tides) is not ported yet.

## Proposed simplified version

Heightmap = noise + islands → thresholds to water/land/tree. River = random walk with width. This family is the most "natural" fit for Minecraft.

## Minecraft notes

The full heightmap can be passed to the reader: in Minecraft height is real, not just a threshold. Proposal: optional per-cell height file (see [map format](../map-format.md)).
