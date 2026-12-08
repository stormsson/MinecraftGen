# Rule: decor (tool `decor`)

[↑ Rules](index.md)

Decorative blocks: torches, banners, cobwebs, barrels, bookshelves... Built from `decor` markers that [post-processing decoration](../post-processing/decoration/index.md) writes. This rule is a [tool](tools.md): it builds what the markers say and decides nothing but the exact block inside the cell.

## Markers (sidecar JSON, map cell coords)

```json
{"kind": "decor", "x": 12, "y": 7, "item": "barrel", "block": "minecraft:barrel[facing=up]", "slot": "floor_wall", "wall": "n", "room": "storage"}
```

- `block`: final block state. The rule reads no catalog and no file.
- `slot`: where in the cell (see below). `wall`: the side of the cell with a wall. `height`: blocks stacked (bookshelf 2).

## What it builds

| Slot | Block |
|---|---|
| `floor_wall` | on the floor, on one of the blocks against `wall` |
| `floor` | on the floor, any block of the cell |
| `wall_mid` | against `wall`, 2nd air block above the floor |
| `wall_high` | against `wall`, top air block |
| `ceiling` | top air block, only where the block above is a ceiling block (never under a light or the open sky) |
| `water` | on top of the water surface |

- Which block of the cell: `crc32("{map seed}:decor:{x}:{y}:{slot}")`, like the [materials](materials.md) rule. Same map and seed, same position.
- A block goes only where the model has air: it never replaces a wall, door, chest or another decoration. If it does not fit, it is skipped.
- Blocks go into the model's objects layer, so the normal build places them and reset clears them.

## Notes

- Enable with `"rules": [..., "decor"]`, after `underground` and `materials`.
- Code: `rules/decor.py`. Tests: `tests/test_decoration.py`.
