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

Re-exporting the same map replaces its functions only. Other dungeons in the pack stay.

## Build in game

1. `/reload`
2. Face where the dungeon should go (north, south, east or west), then `/function mcgen:stronghold_42`. Chat says `building...` then `built`.
3. Step on the pressure plate in front of you: it teleports you to the entrance `<` (rule [start_teleport](../rules/start-teleport.md)).
4. `/gamemode adventure` for the player.

## Reset (testing)

`/function mcgen:reset` puts the player back where they stood before the build, removes the dungeon and the plate, and lays the ground back (`export.ground`, default superflat: grass, dirt, dirt, bedrock). Then build another map. One dungeon only: `/function mcgen:<id>/reset`. Anything else built inside the box is also removed.

The dungeon starts 10 blocks in front of you, centred on where you look, with its floor level with the block under your feet. The map keeps its orientation (top = north), so the entrance `<` can be on any side. With `--placement feet` you stand on the `<` cell instead. Build underground (dig a pit, or `/tp` down) for a dungeon inside rock, or on flat ground for a ruin with walls in the open.

## config.json

```json
{
  "minecraft_dir": "%APPDATA%/.minecraft",
  "world": "My Adventure World",
  "port": 25565,
  "export": {"placement": "front", "player": "@s", "rules": ["start_teleport"], "anchor": "entrance", "fill_limit": 32768, "max_commands_per_part": 2000, "max_blocks_per_part": 131072},
  "palette": {
    "interior_height": 3,
    "foundation": "minecraft:stone",
    "light": {"block": "minecraft:glowstone", "spacing": 6},
    "glyphs": {"#": {"kind": "wall", "block": "minecraft:deepslate_bricks"}}
  }
}
```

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
