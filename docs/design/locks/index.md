# Locks and keys

[↑ Design](../index.md)

Can a dungeon have doors and chests that only a specific key opens, in **vanilla Java 1.21.x** with our data pack? **Yes.** Chests are native (the `lock` component). Doors need a little logic (a tick check or a click detector), because vanilla has no lockable door. Research only: no code yet.

## Documents

- [Mechanics](mechanics.md): vanilla options for locks, keys and key look, with commands and version notes.
- [Generation and rule](generation.md): map markers, sidecar JSON, a `locks` rule, exporter changes needed, kid-friendly rules.

## Summary

| Need | Best option | Logic | Works with today's rule hooks? |
|---|---|---|---|
| Locked chest / barrel | container `lock` component | none (native) | yes, `on_built` only |
| Locked door, easy (young kids) | iron door opens when the key is **anywhere in the inventory** within 2 blocks | `tick` function, `execute if items` | no: needs a tick hook |
| Locked door, "use the key" | invisible `interaction` entity in the doorway + advancement | event, no tick | no: needs extra data pack files (advancement JSON) |
| Reward box | vault block with a custom `key_item` | native, once per player | yes |
| Key look | tripwire hook or trial key, colored `item_name`, `lore`, glint; `item_model` (1.21.4+) | none | yes |

- **Key identity** = `custom_data`, e.g. `{mcgen_key:"<dungeon>:red"}`. Never match on the name: name syntax changed in 1.21.5 and names can be faked with an anvil. The dungeon id in the value stops a key from one dungeon opening another.
- **Color is the language**: red key, red frame around the red door. A kid reads it at once.
- **Adventure mode** is required, otherwise the player breaks the chest or digs around the door.
- **Version split**: the data pack accepts pack format 48 (1.21) and up, but `lock` syntax changed in 1.21.2 and text syntax in 1.21.5. Pin one target version (open point in [target](../../minecraft/target.md)), or emit the version-safe subset only.

## Status

The proximity door is implemented as the tool `colored_lock`, rule [locks](../../rules/locks.md). It uses command blocks under the door instead of a tick hook, so no exporter change was needed. The generator side (choosing doors and key cells) is not done yet; see [tools](../../rules/tools.md).

## Suggested order

1. Locked chests + keys in chests (rule only, no exporter change).
2. Proximity door (adds an `on_tick` hook to the rule base).
3. Click-to-unlock door and vault rewards (adds a hook for extra data pack files).

The placement algorithm (keys before locks, solvability check) is already in [Puzzles: generation](../puzzles/generation.md#placement-algorithm-lock-and-key).
