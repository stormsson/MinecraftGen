# Roadmap di implementazione

[↑ DCSS generator](index.md)

Ordine proposto: ogni passo produce un dungeon giocabile in Minecraft e riusa il precedente. Complessità crescente, primitive condivise prima.

| # | Passo | Generatori DCSS di riferimento | Nuovi glifi | Perché qui |
|---|---|---|---|---|
| 0 | **Fondamenta**: modello griglia, RNG con seed, writer/reader `.txt`, anteprima ASCII/PNG, `zonify`, connettività, retry, scale (BFS) | `zonify`, `_dgn_verify_connectivity` | `# . + < >` | tutto il resto ci si appoggia; il lettore MCP si testa su una mappa fissa |
| 1 | **Caverna spotty** | `layout_caves` (`spotty_map`) | - | il generatore più semplice: valida la pipeline end-to-end |
| 2 | **Stanze e corridoi** (roguey, poi basic) | `layout_roguey`, `layout_basic` | - | il "dungeon antico" classico |
| 3 | **Labirinto** (backtracker + cicli) | `dig_maze`, `layout_grid_maze` | - | piccolo, riusa la griglia di celle del passo 2 |
| 4 | **Caverne avanzate**: automa cellulare, `delve` | `layout_twisted_cavern` | - | varietà di caverne con pochi parametri |
| 5 | **Città / fortezza** (scatole sovrapposte, poi BSP) | `layout_chaotic_city`, `layout_stronghold` | `,` pavimento all'aperto | introduce interno/esterno |
| 6 | **Acqua e lava come extra**: laghi, fiumi, pozze | `_build_lake`, `_build_river`, `add_pools` | `~ w l` | si applica sopra i layout già fatti |
| 7 | **Rumore e natura**: caverne a rumore, foresta, palude a heightmap | `layer_cave`, `twisted_forest`, `basic_swamp` | `t` | prima altezza vera (file opzionale) |
| 8 | **Prefab / vault**: formato prefab, stamp, rotazioni, aggancio `@` | `.des` minivault | `@`, marker | contenuto "avventura" dentro i layout |
| 9 | **Composti**: quadranti con generatori diversi, sale concentriche, layout multi-livello collegati da `<` `>` | `twisted_cross`, `pan_divisions`, `onion` | - | combina tutto |
| 10 | **Hyper**: stanze agganciate ai muri, hypervault maze | `hyper_*.lua`, `v_layouts.lua` | - | il più complesso, ha senso solo con molti prefab |

Fuori scope (per ora): Abyss (mappa che cambia mentre giochi), Shoals completo con maree, geoelf.

## Definizione di "fatto" per ogni passo

- `python -m ... --gen <nome> --seed N --out mappa.txt` produce una mappa valida (connessa, area minima).
- Test: stesso seed → stessa mappa; 100 seed senza errori.
- Il lettore la costruisce in Minecraft senza modifiche al lettore (salvo nuovi glifi).
