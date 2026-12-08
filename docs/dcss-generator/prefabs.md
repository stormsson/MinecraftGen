# Prefabs

[↑ DCSS generator](index.md)

Hand-made rooms (boss room, treasure, altar...) stamped into any generated layout. Simplified port of DCSS minivaults: see [06 - Vaults and prefabs](generators/06-vaults-prefabs.md) for the DCSS side and `mcgen/prefab.py` for the code.

## Using them

```
python -m mcgen --list-prefabs
python -m mcgen --gen basic --seed 7 --prefabs 3 --out maps/basic_7.txt --png
python -m mcgen --gen maze --seed 7 --prefabs 1 --prefab-tags boss --out maps/boss_7.txt
python -m mcgen --gen forest --seed 7 --prefab altar_shrine,treasure_hall --out maps/forest_7.txt
```

- `--prefabs N`: N random prefabs, chosen by `WEIGHT`, never the same one twice.
- `--prefab a,b`: these prefabs, always placed (then `--prefabs` adds random ones).
- `--prefab-tags t1,t2`: random picks only among prefabs with one of these tags.
- In Python: `generate("basic", 7, prefabs=3, prefab_tags="treasure")`.

If a prefab finds no room, or is cut off from the rest, the whole attempt is retried with a new derived seed (as for any invalid map). The map then gets a [sidecar JSON](map-format.md#sidecar-json-step-8-implemented) with the prefab boxes and markers.

## File format

Files: `mcgen/prefabs/*.des`, any number of prefabs per file. A subset of the DCSS `.des` format:

```
# Lines starting with "# " outside MAP are comments.
NAME:   treasure_closet      # unique across all files
TAGS:   treasure             # free words, used by --prefab-tags
WEIGHT: 10                   # optional, default 10
SUBST:  ? = #:1 .:2          # optional, repeatable
MAP
###@###
#.....#
#.###.#
#.#C#.#
#.#+#.#
#.....#
#######
ENDMAP
```

(Comments after a value are shown here for explanation only: they are not allowed in the files.)

Glyphs in `MAP`:

| Glyph | Meaning |
|---|---|
| any [ADR 0002](../architecture/decisions/0002-map-format-ascii.md) glyph | stamped as is (`#`, `.`, `+`, `~`, `,`, `t`...) |
| `C` `M` `B` `A` `F` | markers: chest, monster spawn, boss, altar, fountain (walkable) |
| `@` | exit: becomes floor, then a corridor joins it to the nearest open cell of the layout |
| ` ` (space) | transparent: the layout under it is kept (for round or irregular rooms) |
| a `SUBST` key | replaced per cell before stamping |

`SUBST: ? = #.` turns each `?` into `#` or `.` (equal chance). `SUBST: ? = #:1 .:3` uses weights. Several keys: `SUBST: ab = .`.

Special tags: `no_rotate`, `no_hmirror`, `no_vmirror` (otherwise each prefab is randomly mirrored and rotated by 90°).

## Rules for a good prefab

The tests (`tests/test_prefab.py`) check the first two for every prefab in the library.

1. Every `+` door sits between two opposite walls (Minecraft door frame).
2. Every `@` is on the outer edge (next to the box edge or a space).
3. Close the room with walls; put at least one `@`. With no `@`, open edge cells are used as exits (DCSS `_pick_float_exits`).
4. Keep it small: up to about 15×11. A big prefab often finds no room in tight layouts (mazes, small caves).
5. Liquids must be surrounded by walls or floor inside the prefab.

## Library (step 8)

| Name | Size | Tags | Content |
|---|---|---|---|
| `treasure_closet` | 7×7 | treasure | a chest behind a door in a small vault |
| `treasure_hall` | 9×7 | treasure | two chests in side rooms with doors |
| `boss_arena` | 15×9 | boss | open hall with random pillars, boss in the middle, two exits |
| `altar_shrine` | 11×7 | altar | rounded shrine, random pillars |
| `fountain_court` | 11×9 | fountain | fountain among shallow pools, four exits |
| `monster_den` | 9×7 | monsters | 3 to 6 monster spawns |
