# 01 - Stanze e corridoi

[↑ Generatori](index.md)

## layout_basic (`dgn-layouts.cc: dgn_build_basic_level`)

1. Griglia piena di muro.
2. Tre *trail* (`_make_trail`): random walk a segmenti dritti di lunghezza `corrlength` (2-15), con probabilità di incrociare corridoi esistenti. Inizio e fine diventano scale.
3. `join_the_dots` collega tutte le coppie di scale: garantisce la connettività.
4. A volte una *big room* o *diamond rooms*.
5. `_make_random_rooms`: N stanze rettangolari (5-33 di solito) piazzate a caso; una stanza è valida solo se tocca un corridoio; porte dove il bordo incontra un pavimento (`_good_door_spot`).
6. `_builder_extras`: laghi, fiumi, pozze.

Aspetto: corridoi lunghi e stanze sparse, molto "dungeon classico".

## layout_roguey (`layout.des`)

Griglia 3×3 di celle; in ogni cella una stanza (`make_box` + `make_box_doors`), a volte una stanza dentro la stanza. Le celle sono collegate da un labirinto *recursive backtracker* (`dig_maze`, passo 2). Risultato: stile Rogue originale.

## Versione semplificata proposta

- **Roguey**: grid N×M di stanze, spanning tree random tra celle adiacenti + qualche arco extra per i cicli, corridoi a L. ~100 righe.
- **Basic**: stanze random non sovrapposte + corridoi a L tra centri (MST su distanze + 10-20% archi extra). Scale = stanza più lontana via BFS.

## Note Minecraft

- 1 cella = 1 blocco dà corridoi larghi 1: troppo stretti. Scala consigliata 2 o 3 blocchi per cella, muri alti 4-5.
- Porte: `oak_door`, o archi vuoti. Soffitto obbligatorio per il feeling "sotterraneo".
