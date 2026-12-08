# Adventure description

[↑ Post-processing](index.md)

The adventure description is written somewhere else. **Format: YAML, validated by a JSON Schema** (decided 2026-12-08, option A below). This page lists what post-processing needs from it, the options considered and a minimal example.

## What post-processing needs

- **Entities**: things to place, each with an `id`, a tool, parameters, and `required` or optional.
- **Texts**: book pages, sign lines, item names and lore, in the player's language.
- **Relations**: which key opens which door, what is behind what, what is near what. Use the [constraint vocabulary](placement.md#constraint-vocabulary-proposal).
- **Difficulty / audience**: e.g. kid-friendly switches, amount of monsters.

It must **not** contain map coordinates. Then one description can be used with many maps.

## Options

| Option | Pros | Cons |
|---|---|---|
| A. YAML file, hand-written or produced by an LLM | readable, easy to edit, comments, easy to validate with a schema | one more format to maintain |
| B. JSON with a JSON Schema | strict, same as the sidecar | harder to write by hand, no comments |
| C. Markdown with front matter (story as prose, entities in YAML on top) | story and data in one file; good for an LLM to write | two parts to keep in sync |
| D. Free text, turned into A or B by an LLM before post-processing | no format for the author | not reproducible unless the converted file is saved |

**Decision:** A (YAML), validated by a JSON Schema. D can be added on top later: an LLM writes the YAML, and the YAML is saved and versioned.

## Minimal example

```yaml
title: The Goblin Cave
audience: kids          # enables kid-friendly checks
items:
  - id: red_key
    tool: colored_lock
    color: red
  - id: goblin_king
    tool: boss
    mob: zombie
    name: Grimtooth
    in_room: boss
    behind: red_key
    required: true
  - id: crown
    tool: special_item
    item: golden_helmet
    name: Crown of the Goblin King
    near: goblin_king
    required: true
  - id: diary
    tool: book
    title: Miner's diary
    close: true
    pages:
      - "Day 1. We found a red door deep in the cave..."
      - "Day 3. The key is somewhere in the old storeroom."
  - id: warning
    tool: sign
    near: red_key
    lines: ["Find the", "RED key"]
monsters:
  amount: few           # few | some | many
  mobs: [spider, zombie]
```

## To decide

1. The JSON Schema itself (fields per tool come from each tool's `TOOL` dict).
2. Who writes it: Anthony, an LLM, or a separate "adventure writer" step.
3. Multi-level adventures: one description per dungeon, or one per adventure with levels inside.
4. Language of texts and whether a description can hold several languages.
