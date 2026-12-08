# 04 - Città e fortezze

[↑ Generatori](index.md)

## chaotic city (`dgn-layouts.cc: dgn_build_chaotic_city_level`)

Pavimento ovunque, poi N scatole (`_box_room`) di muro con interno vuoto e porte casuali, a volte sovrapposte. A volte un ottagono o una scacchiera. Semplice, effetto "rovine".

## omnigrid (`omnigrid.lua`, `layout_stronghold`, `irregular_city`, `cellular_growth`)

- `omnigrid.subdivide`: **BSP**. Divide un rettangolo in due con probabilità `subdivide_initial_chance`, che cala per livello di profondità (`subdivide_level_multiplier`), fino a `minimum_size`.
- Ogni foglia è una cella con lista di bordi verso le celle vicine.
- Si scelgono celle come "edificio", "cortile", "muro"; `render_room` disegna la scatola e apre porte sui bordi in comune.
- `cellular_growth`: dai semi, le celle-muro si propagano a celle adiacenti con regole sui gruppi di vicini.

## Versione semplificata proposta

1. Chaotic city: scatole random su pavimento. ~50 righe.
2. BSP: split ricorsivo → stanze nelle foglie → porte sui lati condivisi → piazza/cortili come foglie vuote. È anche la base per una **fortezza** (aggiungi cinta muraria e torri agli angoli).

## Note Minecraft

Città e fortezze rendono bene **all'aperto o in caverna enorme**: muri esterni alti, tetti per gli edifici, cortili senza soffitto. Il lettore deve sapere cosa è "interno" e cosa "esterno": serve un glifo per il pavimento all'aperto (vedi [formato mappa](../formato-mappa.md)).
