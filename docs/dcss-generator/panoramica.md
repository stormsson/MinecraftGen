# Panoramica: come DCSS genera un livello

[↑ DCSS generator](index.md)

## Concetti

- **Griglia 2D** di 80×70 celle (`GXM`, `GYM` in `defines.h`). Ogni cella ha una *feature* (muro, pavimento, acqua, porta, scala…). Nessuna altezza, salvo heightmap temporanee (Shoals, Swamp).
- **Map / vault**: tutto è una "map" definita in file `.des` (`dat/des/**`). Anche i layout procedurali sono map, con `ORIENT: encompass` (occupano tutto il livello) e tag `layout`, e il corpo è codice Lua invece di una griglia ASCII.
- **Glifi**: la griglia ASCII usa caratteri fissi: `x` roccia, `c` pietra, `v` metallo, `b` cristallo, `.` pavimento, `+` porta, `w`/`W` acqua profonda/bassa, `l` lava, `t` albero, `{ } ( ) [ ]` scale, `@` punto di aggancio, `0-9` mostri, `d-k` oggetti. Il lavoro è prima su glifi, poi i glifi diventano feature.
- **Tag e peso**: `DEPTH` (rami/livelli), `WEIGHT`, `TAGS` scelgono quale map usare dove. È un sistema di *selezione pesata* separato dagli algoritmi.

## Pipeline (`dungeon.cc`)

1. `_builder_normal()`: sceglie un vault primario. Se non c'è un vault fisso per quel livello, pesca una map con tag `layout` (`random_map_for_tag("layout")`) ed esegue il suo Lua.
2. Il layout scrive glifi sulla griglia, poi `theme.*` sostituisce i glifi generici con quelli del ramo (es. muri di pietra in Dis).
3. `_build_dungeon_level()` piazza poi, in ordine: ingressi ai rami, *chance vault*, *minivault*, vault extra, rovina (`_ruin_level`), unique, trappole, teletrasporti.
4. `_dgn_verify_connectivity()`: se il livello non è tutto connesso, **veto** e si rigenera da capo.
5. Mostri, oggetti, fix di muri e scale.

Idea da riprendere: **layout di base + stamp di vault + validazione con retry**.

## File chiave

| File | Ruolo |
|---|---|
| `crawl-ref/source/dungeon.cc` | orchestrazione, piazzamento vault, connettività |
| `crawl-ref/source/dgn-layouts.cc` | layout C++ classici: basic, bigger room, chaotic city, fiumi, laghi |
| `crawl-ref/source/dgn-delve.cc` | `delve`: caverne tortuose a crescita cellulare |
| `crawl-ref/source/dgn-irregular-box.cc` | stanze rettangolari con muri irregolari |
| `crawl-ref/source/dgn-height.cc`, `dgn-swamp.cc`, `dgn-shoals.cc` | heightmap a isole, palude, coste |
| `crawl-ref/source/dgn-proclayouts.cc` | layout a funzione (rumore, Worley, Abyss) |
| `crawl-ref/source/l-dgnbld.cc` | primitive esposte al Lua: `fill_area`, `make_box`, `join_the_dots`, `spotty_map`, `smear_map`, `widen_paths`, `delve`, `add_pools`… |
| `dat/des/builder/layout*.des` | definizioni dei layout (Lua) |
| `dat/dlua/layout/*.lua` | librerie Lua: `procedural`, `omnigrid`, `zonify`, `hyper`, `geoelf`, `theme` |
| `dat/dlua/v_*.lua` | motore "hypervaults" del ramo Vaults |
| `dat/des/{variable,serial,branches,portals,...}` | vault fatti a mano (prefab ASCII) |

## Licenza

DCSS è GPL v2+. Reimplementare gli **algoritmi** è libero; tradurre il codice riga per riga o copiare le griglie dei vault rende il nostro codice derivato (GPL). Consiglio: reimplementare dalle idee, e scrivere vault nostri.
