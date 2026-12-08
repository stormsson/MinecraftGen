# Inputs

[↑ Post-processing](index.md)

| Input | Source | Required | Notes |
|---|---|---|---|
| Map grid `name.txt` | generator (`mcgen`) | yes | [ADR 0002](../architecture/decisions/0002-map-format-ascii.md) legend |
| Sidecar `name.json` | generator | no | entrance, exit, prefab boxes and tags, existing markers (`C M B A F`). Without it, entrance and exit come from `<` and `>` in the grid. See [map format](../dcss-generator/map-format.md#sidecar-json-step-8-implemented) |
| Adventure description | written elsewhere (by hand, by an LLM, by another tool) | no | what to place: keys and locks, monsters, items, texts. Format: YAML + JSON Schema, loaded by `postprocess.load_description`, see [adventure description](adventure-description.md). Without it, the step can still fill markers with defaults |
| Tool catalog | `TOOL` dicts exposed by each rule in `rules/` | yes | parameters, allowed values, limits per level, grid check. See [tools](tools.md) |
| Seed | CLI / caller | yes | for every random choice |
| Options | `config.json`, section to define (e.g. `"postprocess"`) | no | difficulty, budgets per tool, kid-friendly switches |

## What the step derives from the map

Computed once, shared by all tools (see [Placement](placement.md)):

- walkable cells (floor `.`, `,`, `~`, markers, doors)
- zones and the room graph (doors are edges)
- critical path from `<` to `>`
- distance of every cell from `<`
- dead ends, chokepoints, cut edges on the critical path
- prefab rooms and their tags (boss room, treasure, altar...)
