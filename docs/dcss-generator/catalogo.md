# Catalogo dei generatori

[↑ DCSS generator](index.md)

Tutti i layout con tag `layout` in `dat/des/builder/` più i builder C++. "Port" = difficoltà stimata di una versione semplificata in Python (1 facile, 5 difficile).

| Layout | Famiglia | Dove in DCSS | Algoritmo in breve | Port |
|---|---|---|---|---|
| `layout_basic` | Stanze classiche | D, Crypt, Depths | trail random + stanze rettangolari + `join_the_dots` tra scale | 2 |
| `layout_roguey` | Stanze classiche | D:9+, Lair | griglia 3×3 di stanze, corridoi a labirinto (backtracker) | 2 |
| `layout_rooms` | Stanze classiche | D, Elf, Crypt | stanze sovrapposte con porte | 2 |
| `layout_bigger_room` | Stanze classiche | D:9+, Lair | un'unica grande sala, a volte a scacchiera | 1 |
| `layout_cross`, `layout_big_octagon`, `layout_forbidden_donut` | Forme | D:9+, Depths | forma geometrica centrale + riempimento | 1 |
| `layout_twisted_cavern` | Caverne | D:4+, Depths | `delve(3,3,…)`: crescita cella per cella con vincoli sui vicini | 2 |
| `layout_twisted_cross/circle`, `spider_delve`, `cocytus_delve` | Caverne | Depths, Zot, Spider | 4 quadranti con delve diversi | 3 |
| `layout_caves` | Caverne | Orc, Slime | `spotty_map` (random walk a macchie) + `zonify` | 1 |
| `layout_layer_cave`, `layout_cave_shapes` | Caverne (rumore) | D:4+, Lair, Snake | simplex/Worley con soglia + bordo, 2 passate | 3 |
| `layout_cave_pods`, `chambers`, `cave_town` | Caverne + stanze | Lair, Snake, Spider | motore `hyper` con stanze-caverna | 4 |
| `layout_cave_pools`, `honeycomb` | Caverne + acqua | D:4+, Snake | caverna + `add_pools` | 2 |
| `layout_chaotic_city` | Città | Lair, Crypt | molte scatole sovrapposte (`_box_room`) con porte | 2 |
| `layout_regular_city` | Città | Lair, Crypt, Dis | griglia regolare di edifici | 2 |
| `layout_stronghold`, `irregular_city`, `onion_city` | Città / fortezze | D:9+, Elf, Pan | `omnigrid.subdivide` (BSP) + stanze con porte | 3 |
| `layout_subdivisions`, `jigsaw`, `overlapping_boxes` | Città | Dis | suddivisione ricorsiva / scatole sovrapposte | 3 |
| `layout_cellular_growth`, `gridville`, `gridlike` | Griglie cellulari | Lair, Zot, Pan | `omnigrid` + automa che fa crescere gruppi di celle muro | 4 |
| `layout_*_grid`, `grid_shapes`, `grid_maze` | Griglie | Lair, Snake, Tar | `hyper` + floor plan a griglia | 3 |
| `layout_hall_layers`, `onion`, `catacombs`, `cathedral_of_symmetry`, `concentric_octagons` | Sale | Lair, Snake, Crypt, Zot | anelli concentrici di forme (cerchio, ottagono…), simmetrie | 3 |
| `layout_loops_ring/cross/corners` | Anelli | D, Elf | corridoi ad anello + stanze attaccate | 3 |
| `layout_geoelf_*` | Geometrici | Elf | griglia di stanze geometriche + corridoi diagonali | 4 |
| `layout_vaults_*` (ring, omnibox, omnicross, omnigrid, quadrants, big_cross, big_room, chaotic_city) | Hypervaults | Vaults | area base dipinta + stanze/vault agganciati ai muri | 4 |
| `layout_vaults_maze`, `maze_snakey`, `maze_bifur` | Labirinti | Vaults | stanza seme, poi stanze agganciate in catena con veto direzionale | 4 |
| `layout_twisted_forest` | Natura | Forest | Worley per i muri, simplex distorto per ruscelli, laghi | 3 |
| `layout_basic_swamp` | Natura (heightmap) | Swamp | isole su heightmap → acqua / pavimento / mangrovie | 2 |
| `layout_shoals` | Natura (heightmap) | Shoals | isole + scogliere + lisciatura + acqua profonda ai bordi | 3 |
| `layout_falls_marsh`, `ice_bergs`, `gehenna_*`, `cocytus_*` | Natura / inferi | Swamp, Geh, Coc | rumore + lava/acqua | 3 |
| `layout_pan_divisions_*` | Composti | Pan | layout diviso in quadranti riempiti da sotto-map | 3 |
| Abyss (`abyss.cc`, `dgn-proclayouts.cc`) | Procedurale infinito | Abyss | funzioni di layout componibili (Worley, rumore, colonne) valutate per cella | 5 |

## Primitive trasversali

Utili a tutti i generatori, da implementare una volta sola:

- `fill_area`, `make_box`, `make_box_doors`, `make_irregular_box`, `make_circle`, `octa_room`
- `join_the_dots`: corridoio tra due punti
- `spotty_map`, `smear_map`: random walk per caverne
- `widen_paths`, `remove_isolated_glyphs`
- `zonify`: flood fill, tiene le N zone più grandi, riempie le altre
- `subst` / `theme`: sostituzione di glifi a fine generazione
- validazione: `minimum_map_area`, connettività, retry
