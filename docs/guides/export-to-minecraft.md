# Export a map to Minecraft

[↑ Guides](index.md)

Turn a generated map into a dungeon in a Minecraft Java 1.21.11 world (the data pack accepts no other version). Design: [Map exporter](../architecture/exporter.md).

## One-time setup

1. Copy `config.example.json` to `config.json` in the repo root. `config.json` is gitignored.
2. Set `minecraft_dir` (folder that holds `saves/`) and `world` (folder name under `saves/`). `port` is the LAN/server port, for the MCP; the exporter does not use it. `%APPDATA%` and `~` are expanded. Without `minecraft_dir`, the default is `%APPDATA%/.minecraft`.
3. In game, the world needs cheats: create it with cheats on, or use *Open to LAN → Allow Cheats*.

## Export

```
python -m mcgen --gen stronghold --seed 42 --out maps/stronghold_42.txt
python -m mcexport maps/stronghold_42.txt
```

Writes `<minecraft_dir>/saves/<world>/datapacks/mcgen/`. Several maps at once: `python -m mcexport maps/*.txt`.

| Option | Use |
|---|---|
| `--world NAME` | other world, overrides `config.json` |
| `--out DIR` | write the pack anywhere (no world check) |
| `--id NAME` | function name, default the map file name |
| `--placement front\|feet\|fixed` | `front` (default): dungeon 10 blocks ahead of you; `feet`: anchor cell at your feet; `fixed`: anchor cell at `export.origin` `[x, z]`, on the ground there; you are teleported there first (the dungeon map then shows you) |
| `--player NAME` | build in front of this player instead of whoever runs the function (for the MCP bot) |
| `--anchor entrance\|center\|corner` | map cell whose floor is level with your feet (and at your feet with `feet`) |
| `--config PATH` | other config file |
| `--dry-run` | print size and command count, write nothing |
| `--no-check` | skip the [checks](../post-processing/checks.md) (reachability, marker cells) that otherwise stop the export of a broken map |
| `--list` | list the dungeons in the pack (from the manifest), write nothing; no map files |
| `--prune ID [ID ...]` | remove these dungeons' functions and manifest entries from the pack; no map files |

`export.scale` (default 2) and `export.origin` (for `fixed`) have no CLI option: set them in `config.json`.

Re-exporting the same map replaces its functions only. Other dungeons in the pack stay.

### Manifest, list and prune

Every export also writes `mcgen_manifest.json` at the pack root, next to `pack.mcmeta` (Minecraft ignores it). One entry per dungeon id: placement, origin, size, world box (`fixed` only), source map path, sha256 of the map and its sidecars, export time (UTC) and scale. Re-exporting an id replaces its entry; the others stay. Format: [Map exporter: manifest](../architecture/exporter.md#manifest).

```
python -m mcexport --list                 # what the pack holds, and from which map
python -m mcexport --prune old_map other  # remove stale dungeons from the pack
```

`--list` also shows ids that have functions but no entry as `unknown (exported before manifests)`; prune or re-export them. `--prune` with an id that is not in the pack fails and removes nothing; it rewrites `mcgen:reset` so it no longer calls the removed dungeons. Then `/reload` in game. Pruning removes functions only: reset a dungeon that is built (`/function mcgen:<id>/reset`) before you prune it, or its blocks stay in the world.

**Overlap warning**: when a `fixed` build's box meets the box of another `fixed` dungeon in the manifest, or of another map in the same export, the export prints a warning with both ids and boxes (it still writes the pack). The check uses x and z only, since the ground level of each spot is found in game; resetting one of the two would clear part of the other. `front` and `feet` builds go where the player stands, so they are not checked.

## With an adventure

Post-processing places the story content (first room, monsters, dungeon map) on a copy of the map. Then export that copy:

```
python -m postprocess maps/stronghold_42.txt tests/fixtures/golden_carrot.yaml
python -m mcexport maps/stronghold_42_golden_carrot.txt
```

The output is `maps/<map>_<adventure>.txt` and its `.json`. See [first room](../post-processing/start-room.md) and [monsters](../post-processing/monsters.md).

## One-command build

When the adventure has a [`map:` block](../post-processing/adventure-description.md#map-block-the-one-command-build) (generator, seed, size, prefabs, params), one command does all four steps: generate, post-process, check, export.

```
python -m mcgen.build tests/fixtures/golden_carrot.yaml
```

| Stage | Output |
|---|---|
| 1. generate (`mcgen`) | `<maps-dir>/<gen>_<seed>.txt`, its `.json` sidecar and `.png` preview |
| 2. post-process (`postprocess`) | `<maps-dir>/<gen>_<seed>_<adventure>.txt` + `.json` (+ `.map.dat`) |
| 3. checks (`postprocess.checks`) | `checks: ok`, or the problems and a stop |
| 4. export (`mcexport`) | the data pack, as `python -m mcexport` |

| Option | Use |
|---|---|
| `--seed N` | post-processing seed; default the map seed (`map.seed`). The map seed itself is in the file |
| `--maps-dir DIR` | folder for the maps of stages 1 and 2 (default `maps`) |
| `--out DIR` | write the pack there instead of the world. The dungeon map file is then not copied into the world either: it stays next to the map (copy it to `<world>/data/map_<id>.dat` by hand) |
| `--world NAME`, `--config PATH` | as for `mcexport` (and `postprocess`) |
| `--dry-run` | maps are written, but no pack and nothing in the world |
| `--no-check` | skip stage 3 and the export's own checks |
| `--search N` | before stage 1, try map seeds `map.seed`, `map.seed + 1`, ... (N at most) in memory and build the first that places every entry with no warning, else the placed one with the fewest warnings. Each try is generate + post-process + checks, under a second; it prints one line per seed and the seed it keeps (put it in `map.seed` to keep it) |

A new adventure with many entries (several phases, locks, puzzles) does not fit every map: some entries find no cell and are skipped with a warning. `--search 30` finds a seed that fits in seconds, instead of building seed after seed by hand.

A stage that fails prints its error and stops the build with exit code 1. Without a `map:` block the build stops before writing anything. Installed with `pip install -e ".[postprocess]"`, the same commands are also console scripts: `mcgen`, `mcgen-postprocess`, `mcgen-export`, `mcgen-build`.

## Build in game

1. `/reload`
2. Face where the dungeon should go (north, south, east or west), then `/function mcgen:stronghold_42`. Chat says `building...` then `built`.
3. Step on the pressure plate in front of you: it teleports you to the entrance `<` (rule [start_teleport](../rules/start-teleport.md)).
4. `/gamemode adventure` for the player.

## Reset (testing)

`/function mcgen:reset` puts the player back where they stood before the build, removes the dungeon and the plate, and lays the ground back (`export.ground`, default superflat: grass, dirt, dirt, bedrock). Then build another map. One dungeon only: `/function mcgen:<id>/reset`. Anything else built inside the box is also removed.

The dungeon starts 10 blocks in front of you, centred on where you look, with its floor level with the block under your feet. The map keeps its orientation (top = north), so the entrance `<` can be on any side. With `--placement feet` you stand on the `<` cell instead. A map with no open-sky cells is built below the surface, with a staircase down to `<`: the [underground](../rules/underground.md) rule does it by default.

## config.json

See `config.example.json` in the repo root for every section: `export` (with `rules`), `palette` and `postprocess`.

- `palette` keys override the defaults in `mcexport/palette.py`. A glyph entry replaces the default entry for that glyph completely.
- `"light": null` disables ceiling lights. `"unknown": null` makes unknown glyphs an error.
- Kinds and fields: [Map exporter: geometry](../architecture/exporter.md#geometry).

## Troubleshooting

| Problem | Fix |
|---|---|
| `Unknown function` | run `/reload`; check the pack with `/datapack list` |
| `failed, chunks did not load in time` | run it again; stay near the build spot |
| Parts of the dungeon missing | `fill_limit` above the game's `commandModificationBlockLimit`: lower it |
| Water floods in | building next to an underground aquifer: move a bit |
