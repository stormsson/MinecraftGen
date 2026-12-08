# Trap catalog

[↑ Traps](index.md)

Vanilla Java 1.21.11. "Cells" = map cells used (1 cell = 1 block column). Kid score: 3 = safe and fun, 1 = can kill or wreck the map.

## Triggers

| Trigger | How it works | Notes for generation |
|---|---|---|
| Pressure plate | Powers itself, the block under it and adjacent mechanisms while stepped on. Stone plate: players and mobs. Weighted plates: signal by entity count. | 1 cell. Easy to hide on matching floor (stone plate on stone). |
| Tripwire | String between two hooks facing each other (max 40 blocks apart). Power on both hooks. Shears cut it silently. | Needs a corridor with walls on both sides. Hooks must face each other. |
| Trapped chest | Gives a signal while open. | "Bait" trap next to loot. |
| Sculk sensor | Detects vibrations within 8 blocks (walking, opening doors). Sneaking does not trigger it. | Teaches "sneak past": good for a kid. No line of sight needed. Blocked by wool. |
| Observer / target block / lever / button | Detect a change / arrow hit / manual. | More puzzle than trap. |
| Position check (datapack or repeating command block) | `execute if entity @a[x=..,y=..,z=..,dx=..]` every tick. | Invisible, any shape, no blocks in the room. Best for code generation. |

## Effects

| Trap | Mechanism | Cells | Wiring | Build | Kid |
|---|---|---|---|---|---|
| **Dart plate** | Plate + dispenser in adjacent wall, facing the plate | 1 + wall | none if adjacent | low | 3 (wind charge, snowball) / 2 (arrow) |
| **Tripwire dart** | Tripwire across corridor + dispenser at corridor end or in side wall | 1-wide line | dust from hook to dispenser, or dispenser next to hook | medium | 3 / 2 |
| **Water push** | Dispenser with water bucket: first pulse places water, second picks it up | 1 + wall | none if adjacent | low | 3 |
| **Wind blast** | Dispenser firing wind charges (1.21): strong knockback, no damage | 1 + wall | none | low | 3 |
| **Potion cloud** | Dispenser with splash/lingering potion (slowness, blindness, levitation) | 1 + wall | none | low | 3 (choose effect) |
| **Checkpoint teleport** | Plate on top of a command block: `tp @p <checkpoint>` + `title` | 1 | none | low | 3 |
| **Trapdoor pit** | Plate powers iron trapdoors in the floor; player falls into a pit | 2x2+ | short dust | medium | 3 with water at bottom and a ladder out; 1 with lava |
| **Collapsing floor** | Sticky pistons under the floor retract | 2x2+ and 2 layers below | yes | high | 2 |
| **Falling blocks** | Sand/gravel/anvil/pointed dripstone held up by a block that a piston removes, or by TNT | corridor + ceiling | yes | high | 1 (suffocation, anvil damage). Kid variant: sand falls *behind* the player and closes the way back |
| **Cage** | Pistons push blocks into the exits, a hidden lever opens them | small room | yes | high | 3 (puzzle to escape) |
| **Mob ambush** | Monster spawner or trial spawner (1.21) hidden near the floor, or command block `summon` | 1 | none | low (spawner via `/setblock` with NBT) | 2-3 (choose mob, e.g. zombies or slimes) |
| **Trial spawner** | Activates when players are near, spawns waves, drops a key for a vault | 1 + vault | none | low | 2 (plays like a mini boss + reward) |
| **Shrieker** | Sculk shrieker gives Darkness. Placed by command it does not summon the Warden by default (`can_summon=false`) | 1 | none | low | 3 (spooky, harmless) |
| **Static hazards** | Powder snow (looks like snow, freezes), cobweb (slow), magma (small damage), sweet berry bush, soul sand (slow) | 1 | none | trivial | 3 |
| **Lava** | Lava behind a piston, dispenser with lava bucket, or pit | 1+ | maybe | medium | 1: kills and destroys items |
| **TNT** | Tripwire/plate to TNT under the floor (desert temple style) | 1 + below | short | low | 1: destroys the dungeon. If used, disable block damage with the TNT gamerule (added in 1.21.2) |

## Effort tiers for generation

1. **No wiring** (mechanism adjacent to the trigger, or command block under the plate). One cell on the map. Start here.
2. **Short wiring** under the floor or inside walls. Needs one free layer under the floor (reader decides floor thickness). Redstone dust reaches 15 blocks.
3. **Multi-cell machines** (pits, collapsing floors, crushers, cages). Hand-made prefabs or NBT structures, not generated wiring.
4. **Logic in commands** (datapack/command blocks): any effect, any distance, no visible wiring. Cheap to generate, less "Minecraft-like" to look at.

## Fairness for a kid

- Give each trap a **tell**: a different floor block (cracked stone bricks, chiseled stone), a hole in the wall (dispenser face), string visible on the floor.
- Prefer traps with a **cost**, not death: push back, slow down, lose time, fight weak mobs.
- Make traps **re-armable** so replay works: dispensers with many items or infinite (command blocks re-arm by themselves).
- Settings that help: `keepInventory` on, difficulty Easy or Peaceful (Peaceful removes hostile mobs, so ambush traps stop working).
