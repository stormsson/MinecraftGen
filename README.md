# MinecraftGen

Dungeon adventures for Minecraft Java Edition, generated from code.

Map generators ported from Dungeon Crawl Stone Soup (DCSS) draw an ASCII dungeon; a
post-processing step places the adventure on it (start room, monsters, locks and keys, forge,
decoration) from a YAML description; an exporter turns the result into a Minecraft data pack
that builds the dungeon in game with `/function`.

## Pipeline

| Step | Command | Output |
|---|---|---|
| 1. Generate a map | `python -m mcgen --gen basic --seed 124 --out maps/basic_124.txt --png` | `maps/basic_124.txt` (ASCII grid), `.png` preview, `.json` sidecar with prefabs |
| 2. Place the adventure | `python -m postprocess maps/basic_124.txt tests/fixtures/golden_carrot.yaml --seed 1` | `maps/basic_124_golden_carrot.txt` + `.json` sidecar with markers |
| 3. Export to Minecraft | `python -m mcexport maps/basic_124_golden_carrot.txt` | `<world>/datapacks/mcgen/` |

Or all three in one command, from the adventure's `map:` block (generator, seed, prefabs):
`python -m mcgen.build tests/fixtures/golden_carrot.yaml` (`--out DIR`, `--dry-run`, `--search N` to find a map seed that places every entry).

In game: `/reload`, then `/function mcgen:<map id>`. See the
[export guide](docs/guides/export-to-minecraft.md).

## Setup

Python 3.11 or newer.

```
python -m venv .venv
.venv/Scripts/activate          # Windows; source .venv/bin/activate elsewhere
pip install -e ".[postprocess]"  # PyYAML and jsonschema, for postprocess
cp config.example.json config.json   # then set minecraft_dir and world
```

`mcgen` and `mcexport` need only the standard library.

## Development

```
python -m unittest      # all tests
ruff check .            # lint (config in pyproject.toml)
```

CI (`.github/workflows/ci.yml`) runs both on Python 3.11, 3.12 and 3.13.

## Layout

| Folder | What |
|---|---|
| `mcgen/` | map generators (DCSS ports), prefabs, PNG preview |
| `postprocess/` | adventure content on a map: description loader, placement tools, checks |
| `mcexport/` | map + sidecar to voxel model to data pack |
| `rules/` | game logic the exporter adds (locks, traps, monsters, objects, materials...) |
| `mccommon/` | small helpers shared by the packages above (standard library only) |
| `docs/` | design and reference docs, start at [docs/index.md](docs/index.md) |
| `examples/` | sample maps and adventure descriptions |
| `tests/` | unittest suite |

## License

GPL-2.0-or-later (the generators are ported from DCSS). See [LICENSE](LICENSE).
