# Items, books and loot placement

[↑ Post-processing](index.md)

Code: `postprocess/items.py` (`place_items`). Registered as the `items` placer in `postprocess/registry.py`, after the [forge](special-rooms.md#forge-room) and before the exit and the [decoration](decoration/index.md). Random stream: `"<seed>:items"`. The [objects rule](../rules/objects.md) builds the result.

## Sources

| Source in the description | Placed as |
|---|---|
| `tool: item` | a `chest` marker with `count` of the item; `in: barrel` sets `container: barrel`. `in: floor` is not built yet: a chest, with a warning |
| `tool: special_item` | a `chest` marker with one stack: the item with `minecraft:item_name` (the entry's `name`), `minecraft:lore` (gray, not italic) and, with `glint`, the enchantment shine. `in: drop` entries are not placed here: their [boss](monsters.md#bosses) holds them |
| `tool: book` | a `book` marker: a lectern (`in: lectern`) or a chest holding the book |
| `loot: {amount, items}` | `few` 3, `some` 5, `many` 8 chests (`source: loot`), each with 2 or 3 stacks drawn from `items` (potions as in the start kit) |

One entry is one container. A `C` anchor with no items is filled by the loot filler first.

## Where

A cell is free when it is room floor (`.` or `,`, at least 5 walkable neighbours) next to a wall (the block stands against it, facing away), not taken, not next to a door, not on `<`, `>` or the entrance staircase line, and more than 2 cells from a puzzle.

Entries follow the [placement constraints](placement.md#constraint-vocabulary):

- `behind: <lock>` / `before: <lock>`: hard (story order), from the lock markers already placed (`postprocess.monsters.story_filter`). `behind: red_door, before: blue_door` is the part of the map between the two doors: one **phase** of the adventure. A lock that was not placed (optional, skipped) drops the constraint with a warning.
- `in_room`, `path`, `distance` as for [monsters](monsters.md#where); `near: <id>`: at most 6 cells from a marker of that entry.

A `required` entry with no cell fails the run (retry with a derived seed); an optional one is skipped with a warning. Loot chests are at least 8 cells apart and prefer cells off the main path.

## Phases: example

```yaml
- id: arco
  tool: special_item
  item: bow
  name: Arco dell'Esploratore
  lore: ["Tira lontano e preciso"]
  glint: true
  behind: porta_rossa
  before: porta_blu
- id: libro_fase_2
  tool: book
  title: "Fase 2: il Sigillo Blu"
  behind: porta_rossa
  before: porta_blu
  distance: close
  pages: ["..."]
```

Full adventure in three phases: [`examples/adventures/la_cripta_dei_tre_sigilli.yaml`](../../examples/adventures/la_cripta_dei_tre_sigilli.yaml).

## Markers

```json
{"kind": "chest", "id": "arco", "source": "arco", "x": 40, "y": 23, "wall": "n",
 "items": [{"item": "minecraft:bow", "count": 1, "components": {"minecraft:item_name": "Arco dell'Esploratore",
            "minecraft:lore": [{"text": "Tira lontano e preciso", "color": "gray", "italic": false}],
            "minecraft:enchantment_glint_override": true}}]}
{"kind": "book", "id": "libro_fase_2", "source": "libro_fase_2", "x": 35, "y": 39, "wall": "w", "in": "lectern",
 "title": "Fase 2: il Sigillo Blu", "author": "?", "pages": ["..."]}
```
