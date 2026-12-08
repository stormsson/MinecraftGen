# Rules

Orchestration: game logic around a dungeon that is not part of the map (teleports, start/end of the adventure, later puzzles and scoring). Code: package `rules/`.

[↑ Index](../index.md)

## How rules work

- A rule is a class in `rules/` with a `name`, an optional `transform(model, ctx)` that restyles the voxel model before commands are made (`model.roles` says what each block is: wall, floor, ground, ceiling, light, air, foundation, mark, bed, stilt, stair), and command hooks returning `.mcfunction` lines:

| Hook | Runs | Use |
|---|---|---|
| `on_start(ctx)` | as the player, at the player, when the build starts | things placed near the player |
| `on_check(ctx)` | at the dungeon origin, after the area is loaded, before any block | verify the dungeon fits; set score `#<id>.fail mcgen` to non-zero to abort |
| `on_built(ctx)` | at the dungeon origin marker, after the last block | things inside the dungeon (`~` = dungeon coords) |
| `on_reset(ctx)` | no position, when the dungeon is reset | undo what the rule placed; find it by entity tag |

- `functions(ctx)` returns extra functions, name -> lines, written as `mcgen:<id>/rules/<rule>/<name>` (`rules.function_name`). Hooks and command blocks call them. Names: lowercase `a-z 0-9 _ . -`, `/` for folders.

- `ctx` (`RuleContext`): `ident` (dungeon id), `namespace`, `anchor` (the anchor cell relative to the origin; `export.anchor`, default the entrance `<`), `markers` (sidecar JSON markers), `ground` (terrain blocks from feet-1 down), `seed`, `generator`, `options` (the `export` config), `model` (the transformed model), `fail_holder` (the score holder for `on_check`), `tag(name)` for entity tags owned by the dungeon.
- The exporter writes the lines to `mcgen:<id>/rules/start`, `rules/check`, `rules/built` and `rules/reset` and calls them. It knows no rule by name.
- Rules return text only: no file access, no map changes.
- Enable in `config.json`: `"export": {"rules": ["start_teleport"]}`. Default: `["underground", "materials", "start_teleport"]`. Order matters: transforms run in list order. `[]` disables all. `config.example.json` enables all rules.
- Rule order: `underground` moves the model, so rules that place things in the dungeon (`start_teleport` for the exit, `locks`, `monsters`, `objects`, `traps`, `puzzles`) go after it.

## Adding a rule

1. New module in `rules/`, subclass `Rule`, set `name`, implement `transform` and/or any of the four hooks.
2. Register it in `RULES` in `rules/__init__.py`.
3. Test the lines in `tests/test_rules.py` (or a `tests/test_<rule>.py`) and add a page here.
4. If the rule is a [tool](tools.md) the generator can place, expose `TOOL` and a grid check.

## Documents

- [start_teleport](start-teleport.md): pressure plate outside the dungeon empties the inventory and teleports to the entrance; victory at the exit, back to the start
- [underground](underground.md): dungeon below the surface, staircase to the entrance, fit check
- [materials](materials.md): varied but consistent wall, floor and ceiling blocks per theme
- [tools](tools.md): concepts the generator places through markers; a rule builds them
- [locks](locks.md): tool `colored_lock`, doors that open only with the key of their color (up to 4)
- [objects](objects.md): tools `book` and `chest`, a lectern with a book, a chest with given items
- [monsters](monsters.md): tool `monster`, mobs at fixed spots in fixed numbers; removes `M` spawners
- [decor](decor.md): tool `decor`, decorative blocks (torches, banners, cobwebs, barrels...) chosen by room type in post-processing
- [traps](traps.md): tool `trap`, one-cell traps on `^` cells (darts, tripwire, potion, checkpoint, sculk, powder snow)
- [puzzles](puzzles.md): tool `puzzle`, a locked key chest next to a puzzle; solving it gives the key of a colored door (shared parts done, puzzle types todo)
