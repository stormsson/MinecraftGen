# 07 - Post-processing

[↑ Generatori](index.md)

Passi comuni dopo ogni layout. Da implementare una volta, all'inizio.

- **zonify** (`zonify.lua`): flood fill delle zone di pavimento; tiene le N più grandi e riempie le altre di muro (o le collega). Evita aree isolate.
- **Connettività** (`_dgn_verify_connectivity`): se il livello non è connesso, veto e rigenerazione con un altro seed.
- **Area minima** (`minimum_map_area.lua`): veto se c'è troppo poco pavimento.
- **remove_isolated_glyphs**, **widen_paths**: pulizia di pixel isolati e allargamento corridoi.
- **theme** (`theme.lua`): sostituisce glifi generici con varianti per ramo (muri di pietra, metallo, alberi). Per noi: tema = palette di blocchi Minecraft, applicata dal lettore.
- **Scale**: entrata e uscita nei punti più lontani (BFS) o da marker del layout.

## Proposta

Pipeline Python comune: `generate(seed, params) → grid → zonify → validate (retry) → place_stairs → write .txt`.
