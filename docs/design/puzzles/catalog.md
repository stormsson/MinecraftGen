# Puzzle catalog

[↑ Puzzles](index.md)

Vanilla Java 1.21.11 only. "Logic" = what detects the solution. "Gen" = effort to generate and build automatically. "Kid" = fit for a child (★ hard … ★★★ easy and fun).

## Overview

| # | Puzzle | Main blocks | Logic | Gen | Kid |
|---|---|---|---|---|---|
| 1 | Key-door | door / iron door, key item | command (`execute if items`) or Adventure `can_break` | low | ★★★ |
| 2 | Hidden door | sticky pistons, hidden button, painting / bookshelf | plain redstone (short) | low | ★★★ |
| 3 | Parkour | blocks over water / lava / void | none (geometry) | low | ★★★ |
| 4 | Target practice | target blocks, bow | target → redstone, AND by command | low | ★★★ |
| 5 | Lever combination | N levers, iron door | command reads lever states | low | ★★ |
| 6 | Lights-out | copper bulbs, buttons | bulbs toggle by themselves; command checks all lit | medium | ★★ |
| 7 | Item-frame dial | item frames, comparators | comparator reads rotation (0-8) | medium | ★★ |
| 8 | Mob arena | spawner / summon, iron door | command: no tagged mob left | low | ★★ |
| 9 | Pressure-plate path | plates, lamps | command: wrong plate → reset | medium | ★★ |
| 10 | Maze | walls, hedges | none | done (maze gen) | ★★★ |
| 11 | Note-block tuning | note blocks | command reads `note` state | medium | ★★ |
| 12 | Crafter recipe | crafter, hoppers | crafter output → comparator | medium | ★ |
| 13 | Redstone repair | broken circuit | Adventure `can_place_on` | medium | ★ |
| 14 | Riddle / sign | signs, lectern, levers | same as lever combo | content-heavy | ★ (reading) |
| 15 | Vault loot | vault block + custom key | native (1.21) | low | ★★★ |

## Details

### 1. Key-door (lock-and-key)
Key = any item marked with `custom_data` and a custom name/color (e.g. "Red key", tripwire hook or dyed item). Door opens when a player with the key stands at it:
`execute as @a[x=..,y=..,z=..,distance=..2] if items entity @s container.* *[custom_data~{key:"red"}] run setblock <door> redstone_block`.
Alternative without logic: Adventure mode + a "key pickaxe" with `can_break` limited to one block type (e.g. `gold_block`) used as the door. Keys can be in chests, dropped by a boss, or given by another puzzle. Colored keys matching colored doors are very readable for a kid.

### 2. Hidden door
2x2 or 1x2 sticky-piston door, triggered by a button hidden in a bookshelf wall, behind a painting, under a carpet, or by a pressure plate in a dark corner. Short redstone that fits a fixed template. Hint options: slightly different block (cracked bricks), a sign, a torch.

### 3. Parkour
Pure geometry: pillars over water (safe), lava (risky), void. Difficulty = gap length (1-3 blocks), height change (±1), block type (slabs, fences, ladders, slime). Kid version: water below, gaps ≤ 2, checkpoint (`/spawnpoint`) at the start.

### 4. Target practice
Target blocks give a redstone pulse when hit. Hit all N targets (or hit them in order) to open the door. Needs a bow and arrows in a chest nearby. Very fun for kids.

### 5. Lever combination
N levers (3-5) on a wall; a hidden command checks `lever[powered=true/false]` for each and powers the door. Solution comes from a clue (sign, colored wool above the right levers, a painting count). Generator picks the solution.

### 6. Lights-out (copper bulbs, 1.21)
Grid of copper bulbs (3x3). Copper bulbs **toggle** on each redstone pulse, so a button that pulses itself + neighbors builds the classic game with no state logic. Lit bulbs give comparator output, or a command checks `copper_bulb[lit=true]` for all. Use waxed bulbs (no oxidation). Generator: start solved, apply random presses → always solvable, and the press count gives difficulty.

### 7. Item-frame dial
Item frames with arrows/items; each rotation gives a comparator level 1-8. Set every frame to the right rotation (clue: a map, arrows painted on the floor). Detection by command (`execute if entity @e[type=item_frame,nbt={ItemRotation:3b}]`) is simpler than comparator wiring.

### 8. Mob arena
Room with an iron door; mobs summoned with a tag when the player enters; door opens when `execute unless entity @e[tag=arena1]`. 1.21 trial spawners do waves natively but give loot, not a signal, so use summon + check. Needs difficulty above Peaceful; choose mob type and count for the kid.

### 9. Pressure-plate path
Floor of plates; only the safe path is correct. Wrong plate → teleport to start (soft fail, no damage). Variant: the path flashes with redstone lamps for a few seconds (memory). Overlaps with traps: share the "wrong plate" mechanism with the traps work.

### 10. Maze
Already covered by the [maze generators](../../dcss-generator/generators/03-mazes.md). Puzzle variants: dark maze (torches only on the right path), hedge maze outdoors, key at the center.

### 11. Note-block tuning
Note blocks next to a sign showing a melody; the player right-clicks each to change its pitch (`note` state 0-24). Command checks the target pitches. Detecting the *order* in which blocks are played is much harder (scoreboard + pulse detection): skip for now.

### 12. Crafter recipe (1.21)
Crafter with ingredients scattered in the dungeon; the right recipe pattern crafts the "key" item, which a hopper/command detects. Interesting but needs crafting knowledge: older kids only.

### 13. Redstone repair
A visible circuit with a gap; the player has to place redstone dust / a torch / a repeater. In Adventure mode the item needs `can_place_on`. Good to teach redstone, hard to make readable.

### 14. Riddles
Signs or a book on a lectern ask a question; answers are levers/buttons. Same logic as #5. Needs text content and the kid's language; good target for later LLM-written content.

### 15. Vault loot (1.21)
The vault block accepts a configurable `key_item` and `loot_table` (block entity `config`). Each player can open it once. Use it as the **reward** at the end of a puzzle chain, not as a door.

## Not practical in vanilla
- Sokoban / push-a-block: players cannot push blocks. Pistons can, but control is clumsy.
- Free-form redstone puzzles generated by code: too hard to route and verify.
