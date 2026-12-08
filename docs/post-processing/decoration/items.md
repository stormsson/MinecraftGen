# Items

[↑ Decoration](index.md)

The item catalog: `postprocess/decor/items.yaml`. One entry per item name used by [rulesets](rulesets.md). Minecraft Java 1.21.11 ids. Adding an item is one entry, no code, as long as its slot already exists.

```yaml
barrel:
  block: "minecraft:barrel[facing=up]"
  slot: floor_wall
  blocks: true
banner:
  block: "minecraft:{color}_wall_banner[facing={away}]"
  slot: wall_high
  color: red
```

| Field | Meaning |
|---|---|
| `block` | block state, a list (one picked per item), or a map by theme with a `default` (`{default: ..., fortress: ...}`). Placeholders: `{away}` = facing away from the wall, `{side}` = the wall side, `{color}`, `{hanging}` (`true` in the ceiling slot), `{n}` (candle count 1-4), `{rot}` (rotation 0-15). Random picks use the room generator |
| `slot` | where in the cell, see below. A list (`slot: [floor_wall, ceiling]`) lets the item use either slot |
| `blocks` | `true` = blocks movement ([safety rules](index.md#safety-rules-fixed-in-code) P1-P4 apply) |
| `slows` | `true` = slows the player (P6 applies) |
| `height` | blocks stacked (bookshelf 2) |
| `color` | default color |

## Slots

The `decor` rule knows these slots. A new slot needs code in the rule. Post-processing chooses the cell; the rule maps it to blocks with the export scale (`cell_blocks` in `rules/base.py`).

| Slot | Block position in the cell (default export scale 2 and interior height 3) | `where` allowed |
|---|---|---|
| `floor_wall` | floor level, one of the blocks against the wall (crc32 pick) | `wall`, `corner` |
| `floor` | floor level, any block of the cell | `wall`, `corner`, `center`, `any` |
| `wall_mid` | on the wall face, 2nd block up | `wall`, `corner` |
| `wall_high` | on the wall face, top block | `wall`, `corner` |
| `ceiling` | top air block, hanging from the ceiling | `ceiling`, `corner`, `center`, `any` |
| `water` | on the water surface, shallow water `~` only | `water` |

## Catalog

| Item | Block | Slot | Blocks / slows |
|---|---|---|---|
| `torch` | `wall_torch[facing={away}]` | wall_mid | |
| `soul_torch` | `soul_wall_torch[facing={away}]` | wall_mid | |
| `lantern` | `lantern` on the floor, `lantern[hanging=true]` at the ceiling | `[floor_wall, ceiling]` | |
| `soul_lantern` | `soul_lantern[hanging=true]` | ceiling | |
| `chain` | `iron_chain[axis=y]` (named `chain` before 1.21.9) | ceiling | |
| `banner` | `{color}_wall_banner[facing={away}]` | wall_high | |
| `candle` | `{color}_candle[candles={n},lit=true]` | floor_wall | |
| `flower_pot` | `potted_poppy`, `potted_dandelion` or `potted_fern` | floor_wall | |
| `carpet` | `{color}_carpet` | floor | |
| `moss_carpet` | `moss_carpet` | floor | |
| `rubble` | slab of the theme floor (`cobblestone_slab`, `andesite_slab`, `cobbled_deepslate_slab`) | floor_wall | |
| `skull` | `skeleton_skull[rotation=...]` | floor_wall | |
| `wither_skull` | `wither_skeleton_skull[rotation=...]` | floor_wall | |
| `bone_block` | `bone_block` | floor_wall | blocks |
| `cobweb` | `cobweb` | `[ceiling, floor]`, corners only | slows (floor only) |
| `glow_lichen` | `glow_lichen[{side}=true]` | wall_mid | |
| `dripstone` | `pointed_dripstone[vertical_direction=down]` (hanging only) | ceiling | |
| `lily_pad` | `lily_pad` | water | |
| `barrel` | `barrel[facing=up]` | floor_wall | blocks |
| `bookshelf` | `bookshelf`, 2 high | floor_wall | blocks |
| `chiseled_bookshelf` | `chiseled_bookshelf[facing={away}]` | floor_wall | blocks |
| `decorated_pot` | `decorated_pot` | floor_wall | blocks |
| `hay_bale` | `hay_block` | floor_wall | blocks |
| `crafting_table` | `crafting_table` | floor_wall | blocks |

Only blocks: no entities (paintings, item frames, armor stands). Blocks go into the model, so a normal build places them and reset clears them, like the [objects](../../rules/objects.md) rule. Containers (barrel, pot) stay empty: loot is the job of the `item` tool. The rule does not run block updates on decoration, so a lantern or lichen stays where it is placed.

## Marker

What post-processing writes for each placed item, and the [decor rule](../../rules/decor.md) reads. The marker carries the final block state, so the rule reads no file and picks nothing but the block inside the cell:

```json
{"kind": "decor", "x": 12, "y": 7, "item": "barrel", "block": "minecraft:barrel[facing=up]", "slot": "floor_wall", "wall": "n", "room": "storage"}
{"kind": "decor", "x": 14, "y": 9, "item": "banner", "block": "minecraft:black_wall_banner[facing=east]", "slot": "wall_high", "wall": "w", "room": "boss"}
{"kind": "decor", "x": 9, "y": 4, "item": "bookshelf", "block": "minecraft:bookshelf", "slot": "floor_wall", "wall": "s", "height": 2, "room": "library"}
```

| Field | Meaning |
|---|---|
| `item` | catalog name |
| `block` | final block state (placeholders resolved) |
| `slot` | the slot used |
| `wall` | side touching a wall (`n`, `e`, `s`, `w`), when the cell has one: wall items go against it |
| `height` | only when more than 1 |
| `room` | ruleset name, for debugging and tests |
