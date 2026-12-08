# Pipeline di generazione

[↑ Architettura](index.md)

```
[Generatore mappa] --> file mappa su disco --> [Lettore mappa] --> MCP --> mondo Minecraft
```

1. **Generatore**: crea una mappa (dungeon, caverna, struttura) e la salva su disco.
2. **File mappa**: rappresentazione intermedia, indipendente da Minecraft. Formato: griglia ASCII, vedi [0002](decisions/0002-map-format-ascii.md).
3. **Lettore**: legge il file e lo traduce in operazioni per l'MCP.
4. **MCP**: costruisce il risultato nel mondo.

Vantaggi: i generatori si testano senza Minecraft; il file si può ispezionare, versionare e rigenerare dallo stesso seed.

## Decisioni collegate

- [0001 - Python per i materiali intermedi](decisions/0001-python-intermediate.md)
- [0002 - Formato mappa: griglia ASCII](decisions/0002-map-format-ascii.md)

## Da definire

- Mappatura celle → blocchi Minecraft.
