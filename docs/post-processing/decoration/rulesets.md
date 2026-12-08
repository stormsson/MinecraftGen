# Rulesets

[↑ Decoration](index.md)

A **ruleset** describes one room type: how to recognise it and what it gets. One YAML file per room type, in `postprocess/decor/rooms/<name>.yaml`. Checked by `postprocess/schema/decor_room.schema.json`.

- **Add a room type**: add a file. No code change.
- **Change a room type**: edit its file.
- **Remove a room type**: delete its file (or set `enabled: false`).

## Example

```yaml
# postprocess/decor/rooms/boss.yaml
name: boss
description: Boss arena. Dark, chains, bones.
priority: 80
match:
  - markers: [B]
  - tags: [boss]
items:
  - item: soul_lantern
    count: {per: 12}
    max: 3
  - item: chain
    count: {per: 16}
  - item: cobweb
    where: corner
    count: 4
  - item: banner
    color: black
    where: wall
    count: [1, 2]
  - item: skull
    where: wall
    count: [1, 3]
  - item: bone_block
    where: corner
    count: [0, 2]
```

## Fields

| Field | Type | Default | Meaning |
|---|---|---|---|
| `name` | text | required | unique; must match the file name |
| `description` | text | | for humans |
| `enabled` | bool | `true` | `false` skips the file |
| `scope` | `room` \| `corridor` \| `water` | `room` | which cells the ruleset decorates ([scopes](#scopes)) |
| `priority` | integer | `0` | higher is tried first |
| `weight` | integer ≥ 1 | `1` | chance among rulesets of the same priority that all match |
| `match` | list of conditions | `[]` | the room matches if **any** entry matches; an entry matches if **all** its conditions hold. Empty list: matches every room |
| `items` | list of item rules | `[]` | what to place, in this order |

## Match conditions

A small fixed vocabulary, computed from `MapInfo` and the sidecar. A new condition needs code; a new combination does not.

| Condition | True when the room... |
|---|---|
| `start: true` | contains `<` |
| `exit: true` | contains `>` |
| `markers: [B, C]` | has at least one of these markers (glyph in the grid) |
| `min_markers: {C: 2}` | has at least that many of each |
| `tags: [boss]` | overlaps a prefab with one of these tags |
| `themes: [cave, nature]` | the dungeon theme is one of these: `mccommon.themes.theme_name(generator, export.theme)` ([materials](../../rules/materials.md)) |
| `outdoor: true` | most cells are `,` |
| `dead_end: true` | has exactly one door |
| `min_cells: 20` / `max_cells: 30` | cell count of the zone in range |
| `on_path: true` / `false` | the critical path crosses / does not cross the room |
| `distance: close` / `far` | the room's nearest cell is in the nearest / farthest third from `<` |

Example: `match: [{dead_end: true, max_cells: 30}, {tags: [storage]}]` = a small dead end, or any prefab tagged `storage`.

## How a room gets its ruleset

1. Take every enabled `room` ruleset whose `match` is true, and that the adventure allows (`decoration.rooms`, generic moods only).
2. Keep those with the highest `priority`.
3. One left: use it. Several: pick one by `weight` with the room's generator (`"{seed}:decor:{zone_id}"`). The pick is always the first draw.
4. None left: the room is not decorated.

So "moods" are just rulesets with the same priority and a weight: `plain`, `storage`, `library`, `abandoned` all have priority 0 and an empty `match`. A special type (boss, treasure) wins with a higher priority.

## Item rules

| Field | Type | Default | Meaning |
|---|---|---|---|
| `item` | catalog name | required | see [items](items.md) |
| `count` | integer, `[min, max]`, or `{per: N, of: ...}` | `1` | fixed; random in range (room generator); or one per N cells, rounded up, at least 1 |
| `count.of` | `cells` \| `wall_cells` \| `water_cells` | `cells` | what `per` counts |
| `max` | integer | none | cap after scaling by `decoration.amount` |
| `where` | see below | from the item's slot | which cells may get it |
| `near_glyph` | `<` `>` `A` `F` `B` `C` | none | only cells within 3 walk cells of that glyph, nearest first. Not the placement constraint `near: <id>` |
| `color` | dye color or list | item default | banners, carpets, candles, beds; a list is picked per item |
| `size` | `[w, h]` | `[1, 1]` | carpets only: a rug of w×h cells on center cells |
| `spacing` | integer | `0` | at least this many cells (Chebyshev) between two items of this rule, e.g. torches |
| `chance` | 0.0-1.0 | `1.0` | the whole rule is skipped unless a draw is below this |

`where` values: `wall` (touches a wall), `corner` (2+ walls), `center` (no wall, all 8 neighbours free floor), `dead_end` (one open side), `water`, `any`. They must fit the item's slot (a torch cannot go to `center`); loading reports a mismatch with the file name.

Placement of one item rule: list the allowed free cells (sorted by `(y, x)`, or by distance for `near_glyph`), filter by the [safety rules](index.md#safety-rules-fixed-in-code), shuffle them with the room generator (`near_glyph`: nearest first, no shuffle), then take cells in that order until `count` items are placed, skipping cells that `spacing` or an earlier blocking item rules out. If fewer cells are free, place what fits. Decoration never fails the run and never warns.

## Scopes

| Scope | Decorates | Ruleset choice |
|---|---|---|
| `room` | room cells of one zone | one per room, as above |
| `corridor` | corridor cells of every zone | highest priority match, per zone |
| `water` | water cells of every zone | highest priority match, per zone |

Corridor and water scopes take wall, ceiling and water items only: floor items (`floor_wall`, `floor`) are for rooms. Corridor and water rulesets use the same `match` conditions on the zone they are in (`themes` is the useful one).

## Overrides

A project or a test can add a folder of rulesets: `config.json` → `"postprocess": {"decor_rooms": ["my_rooms/"]}`, the same section as `safe_radius` and `spacing`. A file with the same `name` as a default replaces it. Folders are read in list order after the defaults.
