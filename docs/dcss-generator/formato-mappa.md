# Formato mappa

[↑ DCSS generator](index.md)

Formato deciso in [ADR 0002 - Formato mappa: griglia ASCII](../architecture/decisions/0002-map-format-ascii.md): **un `.txt` per livello, griglia ASCII stile DCSS**. Questa pagina propone solo le estensioni per i generatori DCSS. Ogni glifo, quando viene implementato, va aggiunto alla legenda dell'ADR 0002, che resta l'unica fonte di verità.

## Estensioni proposte (bozza)

| Glifo | Significato | Introdotto al passo ([roadmap](roadmap.md)) |
|---|---|---|
| `,` | pavimento all'aperto (senza soffitto) | 5 - città |
| `~` | acqua bassa (1 blocco) | 6 |
| `w` | acqua profonda | 6 |
| `l` | lava | 6 |
| `t` | albero / vegetazione che blocca | 7 |
| `@` | punto di aggancio (solo nei prefab, non nelle mappe finali) | 8 |
| `A`-`Z` liberi | marker di contenuto (prefab NBT, mostro, forziere), significato nel file JSON accanto | 8 |

Regole: griglia rettangolare (righe di pari lunghezza), bordo esterno sempre muro o vuoto, UTF-8 senza tab.

## Metadati opzionali (dal passo 7-8)

Come previsto dall'ADR, un `nome.json` accanto a `nome.txt`, solo quando serve:

```json
{
  "generator": "delve",
  "seed": 1234,
  "params": {"ngb_min": 3, "ngb_max": 3},
  "markers": {"A": {"type": "structure", "id": "boss_room"}},
  "height_file": "nome.height.txt"
}
```

`nome.height.txt` (opzionale): stessa griglia, una cifra `0-9` per cella = offset di altezza del pavimento. Serve per caverne e natura.

## Cosa resta al lettore (non nel file)

Scala cella → blocchi, altezza muri e soffitto, palette di blocchi (tema), coordinate di origine nel mondo.
