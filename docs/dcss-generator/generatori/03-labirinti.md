# 03 - Labirinti

[↑ Generatori](index.md)

Il vecchio portale *Labyrinth* non esiste più in DCSS. Oggi i labirinti sono:

- `dig_maze` in `layout_roguey`: recursive backtracker su griglia a passo 2.
- `layout_grid_maze` (`layout_grids.des`): labirinto su griglia del motore `hyper`.
- `layout_vaults_maze`, `maze_snakey`, `maze_bifur` (`v_layouts.lua`): una stanza seme, poi stanze agganciate una all'altra. Una funzione di *veto* sulla direzione di aggancio dà la forma: `snakey` alterna verticale e orizzontale ogni 1-2 stanze; `bifur` va dritto per 2-3 stanze poi si apre.

## Versione semplificata proposta

1. Backtracker su griglia di celle (muri sottili tra celle) → render a passo 2.
2. Varianti cheap: rimozione di K muri per creare cicli (labirinto "imperfetto"), stanze inserite prima del labirinto (stile "rooms and mazes").
3. Più avanti: maze di stanze in stile hypervault, dopo i vault (scheda 06).

## Note Minecraft

Muri alti almeno 3 blocchi per non vedere oltre; soffitto o barrier per evitare scorciatoie. Labirinto con siepi (`oak_leaves`, persistenti) per la variante all'aperto.
