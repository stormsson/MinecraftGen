# Generation and the `locks` rule

[↑ Locks and keys](index.md)

> Historical design. The built markers and rule are in [rules: locks](../../rules/locks.md).

How a lock and its key go from the generator to blocks. Proposal only; no code in `mcgen/`, `mcexport/` or `rules/` is changed.

## Map markers

Free uppercase letters (C M B A F are taken):

| Glyph | Cell | Meaning |
|---|---|---|
| `L` | door cell (instead of `+`) | locked door |
| `K` | floor cell | key (in a chest by default) |

Details go in the existing `markers` list of the sidecar JSON. New optional fields: `id`, `key`, `color`, `in`, `locked_by`.

```json
"markers": [
  {"glyph": "K", "kind": "key",  "x": 21, "y": 5,  "id": "red", "color": "red", "in": "chest"},
  {"glyph": "L", "kind": "lock", "x": 40, "y": 12, "key": "red", "style": "proximity"},
  {"glyph": "C", "kind": "chest", "x": 60, "y": 9, "locked_by": "red"}
]
```

- `in`: `chest` | `barrel` | `floor` (item entity, glowing) | `boss` (drop) | `puzzle:<id>` (a puzzle gives it).
- `style`: `native` (chests only), `proximity`, `click`. Default from config.
- `locked_by` on an existing chest marker turns it into a locked chest: no new glyph.
- Key id in game = `"<dungeon ident>:<id>"`.

## Who places them

1. **Now**: hand-edited sidecar, or prefabs whose `.des` already contain `K` / `L`.
2. **Now too**: [post-processing lock placement](../../post-processing/locks.md). Originally planned as a lock-and-key pass in `mcgen` post-processing, using the algorithm in [Puzzles: generation](../puzzles/generation.md#placement-algorithm-lock-and-key) (cut edge on the critical path, key on the start side, solvability check by simulated walk). It writes the glyphs and the marker entries above.

## The rule

A `locks` rule in `rules/`, enabled in `export.rules`. It knows nothing about generators; it reads `ctx.markers`.

| Hook | Lines |
|---|---|
| `transform` | `L` cells become iron door + colored frame (roles `door`, `wall`) |
| `on_check` | fail if a `lock` has no `key` marker with the same id (cheap sanity check) |
| `on_built` | key containers with the key item; locked chests (`lock` component); `interaction` or `marker` entities tagged `ctx.tag("lock.<id>")` |
| `on_tick` *(new)* | proximity checks, one line per unopened lock |
| `files` *(new)* | advancement JSON for `click` locks |
| `on_reset` | kill tagged entities; `clear @a *[custom_data~{mcgen_key:"<ident>:..."}]` is optional (see open points) |

## Exporter changes needed

- `L` and `K` in the palette (`L` as a door kind with `minecraft:iron_door`, `K` as floor + mark).
- Two optional rule hooks: `on_tick(ctx)` → `mcgen:<id>/rules/tick`, called from a `#minecraft:tick` entry that runs only while the dungeon exists; `files(ctx)` → `{relative path: text}` for advancements or loot tables. Both keep "rules return text only".
- A target-version option (for `lock` and text syntax), see [index](index.md#summary).

## Kid-friendly rules

- Key and door share one color, shown three ways: key name, door frame, a banner or wool block. Add a shape too (tripwire hook vs trial key) for color-blind players.
- Keys are **not consumed** and doors **stay open** once opened. No soft-locks.
- Max 3-4 locks per level, one color each. Keys before locks is enforced by the solvability check.
- Default style for young kids: `proximity` with key anywhere in the inventory. `click` for older kids.
- Lost key: a spare in a chest near the start of each key's area, or the reset function gives all keys again.
- Wrong key or no key: a short title ("Find the RED key"), never damage.
- Last lock opens a reward: vault with a golden key, or a chest.

## Open points

- Pin the Minecraft version (affects `lock`, text components, `item_model`).
- Should `on_reset` take keys back from players? Taking items is surprising; leaving them lets old keys sit in the inventory (harmless thanks to the dungeon id).
- Multiplayer: proximity opens for everyone (fine for co-op). Vault is per player.
