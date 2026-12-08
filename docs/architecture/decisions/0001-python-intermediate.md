# 0001 - Python per i materiali intermedi

[↑ Decisioni](index.md)

**Stato:** accettata

## Contesto

I generatori producono file intermedi che poi alimentano l'MCP. Serve un linguaggio rapido per prototipare algoritmi di generazione mappe.

## Decisione

Usare Python per generatori e lettore della mappa.

## Conseguenze

- Prototipazione rapida, buone librerie (numpy, noise, ecc.).
- Il codice C++/Lua di DCSS va riscritto, non riusato.
