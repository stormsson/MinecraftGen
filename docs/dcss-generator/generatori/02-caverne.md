# 02 - Caverne

[↑ Generatori](index.md)

## spotty_map / smear_map (`l-dgnbld.cc`, usato da `layout_caves`)

Random walk: parte da un punto, a ogni iterazione sceglie una cella vicina a un pavimento esistente e scava un blocco 3×3 (o a croce se `boxy=false`). 300-2000 iterazioni. Poi `zonify` tiene la zona più grande. **Il più semplice di tutti.**

## delve (`dgn-delve.cc`, `layout_twisted_cavern`)

Algoritmo "delve" (crescita cellulare guidata):

- Si parte da un seme, una lista `store` di celle candidate.
- Si estrae una cella a caso tra le ultime `top` (parametro che controlla quanto è "ramificato").
- Si scava solo se il numero di vicini scavati è tra `ngb_min` e `ngb_max` (1-8), e se non unisce due gruppi separati, salvo con probabilità `connchance`.
- Continua fino a `cellnum` celle.

Parametri → forme molto diverse: `(3,3)` tortuoso, `(1,2)` cunicoli stretti, `(3,8)` caverne larghe. ~300 righe C++, porta diretto.

## Rumore (`layout_layer_cave`, `cave_shapes`, `procedural.lua`)

Funzione `f(x,y)` composta da simplex 3D o Worley, più `border` (spinge a muro i bordi). Soglia: `f < limit → pavimento`. Seconda passata che aggiunge o toglie "stanze" blob. Poi `zonify`. Veloce da fare con `opensimplex` o `noise` in Python.

## Automa cellulare classico

DCSS non lo usa in forma pura (B5678/S45678), ma è il gemello naturale di `spotty_map` e conviene averlo: 45% muro random, 4-5 iterazioni di smoothing.

## Versione semplificata proposta

Ordine: `spotty` → automa cellulare → `delve` → rumore. Tutti producono solo `#`/`.`, quindi riusano lo stesso post-processing.

## Note Minecraft

Le caverne si prestano a **variare l'altezza del soffitto** (es. altezza = distanza dal muro più vicino, clamp 3-8) e del pavimento con un rumore leggero. Va nella fase del lettore, non nella mappa 2D.
