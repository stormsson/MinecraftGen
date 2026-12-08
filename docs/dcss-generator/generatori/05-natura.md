# 05 - Natura

[↑ Generatori](index.md)

## Heightmap a isole (`dgn-height.cc`, `dgn-swamp.cc`, `dgn-shoals.cc`)

- `dgn_island_centred_at`: somma "macchie" di altezza attorno a un centro (punti random in un raggio).
- **Swamp**: heightmap iniziale -19, griglia di macchie ogni 4 celle con jitter, poi soglie: alto → acqua bassa, medio → pavimento, basso → acqua bassa, molto basso → mangrovie. Bordo di mangrovie.
- **Shoals**: isole, scogliere, lisciatura (`dgn_smooth_heights`), acqua profonda ai bordi, flora a cluster. Tra i più complessi.

## Foresta (`layout_twisted_forest`)

Worley-diff per gli alberi, simplex distorto per ruscelli, laghi opzionali; il pavimento resta dove la funzione è sotto soglia.

## Fiumi e laghi (`_build_river`, `_build_lake`)

Fiume: cammino che attraversa la mappa con larghezza variabile. Lago: blob con bordo irregolare. Usati come *extra* sopra altri layout.

## Versione semplificata proposta

Heightmap = rumore + isole → soglie verso acqua/terra/albero. Fiume = random walk con larghezza. Questa famiglia è la più "naturale" per Minecraft.

## Note Minecraft

L'heightmap si può passare **intera** al lettore: in Minecraft l'altezza è vera, non solo una soglia. Proposta: file opzionale con altezze per cella (vedi [formato mappa](../formato-mappa.md)).
