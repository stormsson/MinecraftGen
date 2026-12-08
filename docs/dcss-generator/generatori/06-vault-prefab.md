# 06 - Vault e prefab

[↑ Generatori](index.md)

Il cuore del contenuto DCSS: migliaia di mappe fatte a mano in `dat/des/`.

## Formato `.des` (sintesi)

```
NAME:   nome_unico
DEPTH:  D:4-10, Lair
WEIGHT: 10
ORIENT: float          # float = ovunque; encompass = tutto il livello; north/south... = sul bordo
TAGS:   no_monster_gen transparent
SUBST:  ? = x.         # ogni ? diventa x o . a caso
NSUBST: 1 = 1:2 / *:.  # sostituzioni con conteggio
MONS:   orc warrior / orc priest
ITEM:   any weapon
KFEAT:  T = fountain
MAP
xxxxx@xxxxx
x....+....x
x.1..T..1.x
xxxxxxxxxxx
ENDMAP
```

`@` sono i punti di aggancio verso il resto del livello. Lua tra `{{ }}` per logica arbitraria.

## Piazzamento (`dungeon.cc`)

- Vault primario (a volte l'intero livello).
- Poi *chance vault*, *minivault* (`ORIENT: float`), vault extra: si cerca un'area libera (non mascherata da altri vault), si timbra la griglia, si collegano gli `@` al resto con corridoi.
- Rotazioni e specchiature casuali, salvo tag `no_rotate`, `no_hmirror`, ecc.

## Motore hyper / hypervaults (`hyper_*.lua`, `v_*.lua`)

Generatore "a stanze agganciate":

1. Si dipinge un'area base (pavimento/muro).
2. Ciclo: scegli un tipo di stanza (codice o vault con tag), cerca un punto di aggancio su un muro esistente (`anchor_wall`), verifica lo spazio con una *usage grid*, piazza, apri una porta.
3. Strategie: `primary`, `open`, `closed`, `random`; veto per direzione/profondità (vedi labirinti).

## Versione semplificata proposta

1. **Stamp**: file prefab nostro nello stesso formato ASCII, con `@` di aggancio e `SUBST` semplice. Rotazione/specchio.
2. **Piazzamento**: dentro layout esistenti, su area di soli muri o pavimento, poi `join_the_dots` dagli `@`.
3. **Hyper**: solo dopo, quando i prefab ci sono.

## Note Minecraft

I prefab sono il posto giusto per contenuto "avventura" (stanza del boss, tesoro, altare). Possono anche riferire una struttura NBT Minecraft invece di una griglia: un glifo marker (es. `S` + id) e il lettore piazza la struttura.
