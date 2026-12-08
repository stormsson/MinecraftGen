# Rule: monsters (tool `monster`)

[↑ Rules](index.md)

Mobs at fixed spots, in fixed numbers. Built from `monster` markers that [post-processing](../post-processing/index.md) writes. This rule is a [tool](tools.md): it builds what the markers say and decides nothing.

## Markers (sidecar JSON, map cell coords)

```json
{"kind": "monster", "x": 56, "y": 41, "glyph": "M", "mob": "minecraft:skeleton", "count": 2, "name": "Bone guard"}
```

- `mob`: entity id. `count`: 1 to 5. `name`: optional, shown above the mob.
- A marker without `mob` summons nothing.

## What it builds

- **No spawners**: every `M` anchor (marker with `glyph: "M"`) loses the zombie spawner the exporter puts in its floor. The floor block is copied from a neighbour. `"monsters_keep_spawners": true` in the `export` section keeps them.
- `count` mobs on the marker's cell, spread over the cell's blocks (scale 2: 4 spots), in the last build phase. Each mob is persistent (no despawn) and tagged `mcgen.mob.<dungeon>`.
- Kid tweaks: slimes are size 1; zombies, husks and drowned are adults.
- Weapons: `/summon` with NBT skips the spawn setup that hands out weapons, so a summoned skeleton has no bow and cannot shoot. The rule sets them (`equipment`, 1.21.5+ NBT; never dropped): skeleton, stray, bogged: bow; pillager: crossbow; vindicator: iron axe.
- `on_reset` and `on_start` (rebuild) run `kill @e[tag=mcgen.mob.<dungeon>]`.

## Notes

- Enable with `"rules": [..., "monsters"]`. See [rule order](index.md#how-rules-work).
- Nothing respawns: a killed mob stays dead until the dungeon is rebuilt.
- Dropped items and XP stay after reset.
