# Room types

[↑ Decoration](index.md)

The default [rulesets](rulesets.md) shipped in `postprocess/decor/rooms/`. Each row is one file; the files have the exact numbers and the `max` caps. Counts use the [item rule](rulesets.md#item-rules) syntax: `n` fixed, `a-b` range, `1/N` = one per N cells (`1/N wall` = per N wall cells). "near `<`" is the item rule field `near_glyph`.

## Special rooms

| Ruleset | Priority | Match | Items |
|---|---|---|---|
| `start` | 100 | `start: true` | torch 2 near `<`; banner (blue) 1; flower pot 1; carpet (blue) 1 rug 2×2 |
| `exit` | 90 | `exit: true` | lantern 2 near `>`; banner (yellow) 1-2 near `>` |
| `boss` | 80 | `markers: [B]` or `tags: [boss]` | soul lantern 1/12 (max 3); chain 1/16; cobweb 4 in corners; banner (black) 1-2; skull 1-3; wither skull 0-1; bone block 0-2 in corners |
| `treasure` | 70 | `tags: [treasure]` or `min_markers: {C: 2}` | candle (yellow) 1/8; decorated pot up to 3; carpet (yellow) rug 2×2; lantern 1 |
| `shrine` | 60 | `markers: [A, F]` or `tags: [altar, fountain]` | candle (white) 2-4 near `A`/`F`; flower pot 1-2; soul torch 2 |
| `outdoor` | 50 | `outdoor: true` | lantern 1/20; barrel 1/30; flower pot 1/30 |
| `storage_small` | 40 | `dead_end: true, max_cells: 30` | barrel 1/6; hay bale 0-2; crafting table 1; cobweb 1-2 in corners |
| `cave` | 10 | `themes: [cave, nature]` | glow lichen 1/8 wall; moss carpet 1/10; dripstone 1/20 ceiling; skull 0-1 |

## Generic moods

Priority 0, empty `match`, picked by weight. In `cave` and `nature` dungeons the `cave` ruleset wins (priority 10), so these are not used. A prefab tagged `monsters` has no ruleset of its own: it uses these moods.

| Ruleset | Weight | Match | Items |
|---|---|---|---|
| `plain` | 3 | | torch 1/6 wall; rubble 1/20 |
| `storage` | 2 | | barrel 1/6 (max 6); hay bale 0-2; crafting table 0-1; torch 1/8 wall |
| `library` | 2 | `themes: [dungeon, fortress]` | bookshelf 1/5 wall; chiseled bookshelf 1; candle 1-2; carpet (red) rug 2×2; lantern 1 |
| `abandoned` | 2 | | cobweb 2-4 in corners; floor cobweb 0-2 in corners; rubble 1/10; skull 0-1; bone block 0-1; no light |
| `crypt` | 1 | `distance: far` | soul torch 1/8 wall; skull 1-2; bone block 1-2; cobweb 1-2 in corners; candle (black) 0-2 |

## Corridor and water

| Ruleset | Scope | Priority | Match | Items |
|---|---|---|---|---|
| `corridor` | corridor | 0 | | torch 1/6; cobweb 0-1 (dead-end corridor end only, ceiling) |
| `corridor_cave` | corridor | 10 | `themes: [cave, nature]` | glow lichen 1/8 |
| `water` | water | 0 | | lily pad 1/10 water cells |

## Adding a room type: example

A kitchen, about 1 in 6 generic rooms, only in fortresses:

```yaml
# postprocess/decor/rooms/kitchen.yaml
name: kitchen
priority: 0
weight: 1
match:
  - themes: [fortress]
items:
  - item: smoker
    where: wall
    count: 1
  - item: barrel
    count: [1, 3]
  - item: cauldron
    count: [0, 1]
  - item: lantern
    slot: ceiling
    count: 1
```

`smoker` and `cauldron` are in the catalog already. If an item you need is missing, add it to [items](items.md) first: one entry, no code. Drop the file in `postprocess/decor/rooms/` (or a `decor_rooms` folder) and it is used on the next run.
