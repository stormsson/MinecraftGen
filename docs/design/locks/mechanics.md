# Lock and key mechanics

[↑ Locks and keys](index.md)

Vanilla Java 1.21.11 (the pinned target). Commands are examples; **check them in game** before coding the rule.

## The key item

Any item works. Mark it, style it, never rely on the name for matching.

| Part | Component | Notes |
|---|---|---|
| Identity | `custom_data={mcgen_key:"d1:red"}` | Stable since 1.20.5. Used by every check below. |
| Base item | `tripwire_hook` (looks like a key), `trial_key`, `ominous_trial_key` | Tripwire hook has no use in Adventure mode, so it is safe. |
| Name | `item_name` (not italic, cannot be confused with an anvil rename) | Text format: JSON string up to 1.21.4, SNBT from 1.21.5. |
| Hint | `lore` ("Opens the red door") | Same text format split. |
| Shine | `enchantment_glint_override=true` | Makes it look special. |
| Look | `item_model="minecraft:trial_key"` on any item | 1.21.4+. Reuses vanilla models, so no resource pack. True custom textures (`custom_model_data` / new models) need a resource pack: skip for now. |
| Stack | `max_stack_size=1` | One key per slot, easier to read. |

Example (1.21.5+ text syntax):

```mcfunction
give @p tripwire_hook[custom_data={mcgen_key:"d1:red"},item_name={text:"Red key",color:"red"},lore=[{text:"Opens the red door",color:"gray",italic:false}],enchantment_glint_override=true,max_stack_size=1]
```

Key inside a chest (`on_built`, dungeon coords):

```mcfunction
setblock ~12 ~1 ~5 chest[facing=south]{Items:[{Slot:13b,id:"minecraft:tripwire_hook",count:1,components:{"minecraft:custom_data":{mcgen_key:"d1:red"}}}]}
```

## Option A: locked container (native)

Chests, barrels, shulker boxes, dispensers, droppers, hoppers, furnaces, brewing stands, beacons. **Not doors.**

- Up to **1.21.1**: string, matches the key's custom name: `chest{Lock:"Red key"}`.
- From **1.21.2**: item predicate, so it can match `custom_data`:

```mcfunction
setblock ~20 ~1 ~8 chest{lock:{items:"minecraft:tripwire_hook",predicates:{"minecraft:custom_data":{mcgen_key:"d1:red"}}}}
```

- The player must **hold** the key in the main hand. Wrong key: the game shows "<chest> is locked!" and plays a sound. Good feedback for free.
- Key is not consumed. Container can still be broken in Survival: use Adventure mode.
- Zero logic, so it is the cheapest option and works with `on_built` today.

## Option B: proximity door (tick check)

Iron door (players cannot open it by hand). A tick function opens it when a player with the key is near:

```mcfunction
# tick, per lock (the exporter would generate one line per lock)
execute positioned <door> if entity @a[distance=..2.5] as @a[distance=..2.5] if items entity @s container.* *[custom_data~{mcgen_key:"d1:red"}] run function mcgen:d1/locks/red_open
```

`red_open` sets both door halves `open=true` (or replaces the door with air), plays `block.iron_door.open` and a particle, then marks the lock as opened (score or kill its marker entity) so the line stops firing.

- `container.*` = anywhere in the inventory: the kid only has to walk up. Use `weapon.mainhand` for the "hold it" variant.
- Works on 1.21.11 (`execute if items` exists since 1.20.5).
- Cost: one cheap `execute if entity` per lock per tick. Fine for tens of locks.
- No tick hook in rules yet. A `repeating_command_block` placed by `on_built` would also work without exporter changes, but needs command blocks enabled; a data pack `tick` is cleaner.

## Option C: click the door with the key (event)

An invisible `interaction` entity (1.19.4+) fills the doorway; right-clicking it fires the advancement trigger `player_interacted_with_entity`, which runs a function. No polling.

```mcfunction
summon interaction ~20.5 ~1 ~8.5 {width:1.01f,height:2.01f,Tags:["mcgen.d1","mcgen.lock","lock.red"]}
```

```json
{
  "criteria": {"use": {"trigger": "minecraft:player_interacted_with_entity",
    "conditions": {"entity": [{"condition": "minecraft:entity_properties", "entity": "this",
      "predicate": {"nbt": "{Tags:[\"mcgen.lock\"]}"}}]}}},
  "rewards": {"function": "mcgen:d1/locks/use"}
}
```

`use` revokes the advancement, finds the nearest `lock.*` entity, checks `weapon.mainhand` against that lock's key, then opens the door or shows a title ("You need the RED key").

- Feels most like a real key. Wrong-key feedback is easy.
- Needs an advancement JSON in the data pack: rules return only `.mcfunction` lines today, so the exporter needs a new hook.
- Note: `default_block_use` does not help for iron doors (right-click on an iron door does nothing), hence the entity.

## Option D: Adventure `can_break` key

A "key pickaxe" with `can_break={blocks:"minecraft:red_concrete"}`; the door is a 1x2 red concrete plug. No logic at all. It feels like digging, not unlocking, and the key becomes a tool: keep as fallback.

## Option E: vault with a custom key

The vault block (1.21) takes `config:{key_item:{...}, loot_table:"..."}`. Each player can open it **once**, and it consumes the key. The key item must match exactly (components included). Use it as the **reward** at the end of a key chain, not as a door.

## Door look

- Iron door inside a frame of the key color (concrete or wool), or a colored banner over it. Same color on the key name.
- "Gate" variant: a 1x2 or 2x3 wall of colored stained glass removed with `fill ... air replace red_stained_glass` (no door block, works for wide gates).
- Sound and particles on open (`block.iron_door.open`, `happy_villager`) make the moment clear for a kid.

## Sources

- [Mojira MC-276950: lock becomes an item predicate in 24w39a (1.21.2)](https://bugs-legacy.mojang.com/browse/MC-276950)
- [Yarn docs: ContainerLock (1.21.2+)](https://maven.fabricmc.net/docs/yarn-1.21.2+build.1/net/minecraft/inventory/ContainerLock.html)
- [Advancement triggers (wiki mirror)](https://wiki.ronlab.site/content/minecraftwiki_en_all_maxi_2025-11/Custom_advancement)
- [Yarn docs: VaultConfig (1.21)](https://maven.fabricmc.net/docs/yarn-1.21+build.9/net/minecraft/block/vault/VaultConfig.html)
