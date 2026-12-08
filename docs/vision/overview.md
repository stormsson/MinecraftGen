# Panoramica

[↑ Visione](index.md)

## Obiettivo

Generare avventure per **Minecraft Java Edition**. Il generatore non scrive direttamente nel mondo: produce un insieme di informazioni (mappe, strutture, metadati) che vengono passate a un **MCP** (server Minecraft MCP), che costruisce l'avventura in gioco.

## Primo modulo: generatori di dungeon

Replicare in modo graduale e semplificato i generatori di mappe del roguelike open source [Dungeon Crawl Stone Soup](https://github.com/crawl/crawl) (strutture, caverne, dungeon antichi, ecc.), per ottenere dungeon diversi in Minecraft. Dettagli in `docs/dcss-generator/`.

## Principi

- Generazione e costruzione separate: la mappa è un file su disco, indipendente dall'MCP.
- Avanzamento incrementale: un generatore alla volta, dal più semplice.

## Da definire

- Versione Java target.
- Elementi dell'avventura oltre alla mappa (quest, NPC, loot, trama).
