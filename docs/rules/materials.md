# Rule: materials

[↑ Rules](index.md)

Walls, floors and ceilings with some variety, but one consistent style per dungeon.

## Requirement

| # | Requirement |
|---|---|
| M1 | One **theme** per dungeon. Default from the generator; override with `export.theme` in `config.json`. |
| M2 | Each surface **role** (wall, floor, ground = floor under open sky, ceiling) is a weighted mix of 2-4 related blocks of the theme. The main block dominates (60-80%). |
| M3 | **Accents** make the structure readable: the wall course right above the floor (*base*) and the visible blocks where a wall turns (*corner*) get a fixed block. |
| M4 | **Deterministic**: block = hash(map seed, position). Same map and seed, same dungeon, on every rebuild. |
| M5 | **Untouched**: lights, `<` `>` and marker floors (spawners, boss floor), foundations, liquids, doors, objects, trees. Gameplay blocks stay recognisable. |
| M6 | Hidden wall blocks (inside thick walls, below ground) use the main block only, to keep big `fill`s. |

## Themes

| Theme | Generators | Walls | Base / corner | Floor | Ceiling | Ground (open sky) |
|---|---|---|---|---|---|---|
| dungeon | basic, roguey, maze, delve, spotty | stone bricks 70, mossy 15, cracked 15 | polished andesite / chiseled stone bricks | polished andesite 60, andesite 25, cobblestone 15 | stone bricks 80, cracked 20 | cobblestone 70, mossy 30 |
| cave | cellular, cave_pools, noise_cave | stone 50, andesite 20, tuff 15, cobblestone 15 | none | stone, andesite, coarse dirt, cobblestone | stone, andesite, tuff | stone, coarse dirt, moss |
| fortress | chaotic_city, stronghold, fortress | deepslate bricks 60, cracked 20, deepslate tiles 20 | polished deepslate / chiseled deepslate | spruce planks 80, dark oak 20 | dark oak planks | cobblestone 50, stone bricks 30, mossy cobblestone 20 |
| nature | forest, swamp | mossy cobblestone 60, cobblestone 25, mossy stone bricks 15 | none | as dungeon | mossy stone bricks | grass 75, moss 10, podzol 10, coarse dirt 5 |

Unknown generators use `dungeon`. Block mixes live in `rules/materials.py` (`THEMES`); theme names and the generator mapping live in `mccommon/themes.py` (`THEME_NAMES`, `GENERATOR_THEME`, `theme_name(generator, override)`), so post-processing can pick the theme without importing `rules`. `rules.materials` re-exports them.

## How

- Uses the `transform` hook: it rewrites `model.shell` before commands are made, guided by `model.roles` (set by the exporter for each shell voxel).
- Seed and generator come from the sidecar JSON, else from the file name `<generator>_<seed>`.
- Cost: 4-10x more commands than a single-block palette (e.g. basic 830 → 4050), still a few ticks.
- Disable: remove `"materials"` from `export.rules`.
