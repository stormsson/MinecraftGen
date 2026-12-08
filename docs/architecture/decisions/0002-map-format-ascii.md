# 0002 - Formato mappa: griglia ASCII

[↑ Decisioni](index.md)

**Stato:** accettata

## Contesto

Serve un formato intermedio tra generatore e lettore. Priorità: semplicità e velocità di delivery.

## Decisione

Un file `.txt` per mappa: una griglia di caratteri, una riga di testo per riga della mappa, un livello per file. Stesso approccio delle mappe DCSS.

Legenda iniziale:

| Carattere | Significato |
|---|---|
| `#` | muro |
| `.` | pavimento |
| `+` | porta |
| `<` | ingresso / scala su |
| `>` | uscita / scala giù |
| ` ` (spazio) | vuoto / roccia piena |

La legenda si estende quando un generatore ne ha bisogno.

## Conseguenze

- Leggibile a occhio, facile da scrivere e testare, diff chiari in git.
- Niente metadati (seed, tema, altezza): se serviranno, si aggiunge un file JSON accanto, senza cambiare la griglia.
- Solo 2D: l'altezza la decide il lettore.
