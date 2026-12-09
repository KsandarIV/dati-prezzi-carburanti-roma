# Prezzi dei carburanti a Roma: snapshot

I prezzi dei carburanti di tutti gli impianti del comune di Roma (codice ISTAT 058091), salvati più volte al giorno in modo automatico con GitHub Actions.

Questo repository contiene solo i **dati**. L'analisi che li usa è in [analisi-prezzi-carburanti-roma](https://github.com/KsandarIV/analisi-prezzi-carburanti-roma).

## Fonte e licenza

- **Fonte:** [MIMIT, Osservatorio Prezzi Carburanti](https://www.mimit.gov.it/it/open-data/elenco-dataset/carburanti-prezzi-praticati-e-anagrafica-degli-impianti), nella versione per comune pubblicata da `cruscotto-italia.dati.gov.it`.
- **Licenza dei dati:** [IODL 2.0](https://www.dati.gov.it/iodl/2.0/) (Italian Open Data License), che permette di riusare e ridistribuire i dati citando la fonte. Chi li riusa deve citare: *MIMIT, Osservatorio Prezzi Carburanti*.
- I file sono copiati **senza modifiche**, come li pubblica la fonte.

## Cosa c'è

```
2026/2026-12/2026-12-02/058091_2026-12-02_0931Z_v1.json
2026/2026-12/2026-12-02/058091_2026-12-02_1431Z_v2.json
```

Una cartella per anno, una per mese e una per giorno, tutte con il nome completo (`2026`, `2026-12`, `2026-12-02`): in ordine alfabetico i file si ordinano per mese, poi per giorno e per ora. La fonte rigenera il file più volte al giorno e noi le salviamo tutte: ogni file è una versione, con nel nome l'ora di generazione in UTC (`0931Z` sono le 09:31 UTC, cioè le 10:31 in Italia) e il numero della versione nel giorno (`v1`, `v2`...). Se ti serve una sola versione al giorno, prendi l'ultima.

Il giorno è quello in cui il file è stato generato (il campo `_generated_at`), non quello del download.

Ogni file ha questi campi:

| Campo | Contenuto |
|---|---|
| `_etl_version`, `_source`, `_source_url`, `_license` | informazioni sulla fonte |
| `_data_last_modified`, `_generated_at` | data dei dati e istante di generazione del file (UTC) |
| `punti` | lista degli impianti (circa 947) |
| `kpi` | indicatori calcolati dalla fonte (numero di impianti, prezzi medi, freshness) |

Ogni impianto in `punti` ha: `id`, `name`, `brand` (bandiera), `tipo` (Stradale o Autostradale), `lat`, `lon`, `indirizzo`, `prezzi` (benzina, gasolio, GPL, metano, HVO; servito o self), `prezzi_extra` (prodotti di marca, come Blue Diesel o V-Power) e `ultimo_aggiornamento`.

## Da sapere prima di usarli

- `ultimo_aggiornamento` è la **data dell'ultima comunicazione** dell'impianto, non dell'ultimo cambio di prezzo: ogni giorno molti impianti aggiornano la data senza cambiare i prezzi.
- I prezzi possono contenere errori di inserimento (per esempio un prezzo di 0,10 €), che la fonte non corregge. Nel progetto di analisi si trovano le regole per segnalarli.

## Giorni mancanti

| Giorni | Motivo |
|---|---|
| prima del 2026-11-12 e dal 2026-11-13 al 2026-11-23 | non raccolti |
| 2026-12-01 | non scaricato in tempo e perso: la fonte tiene solo l'ultimo file |

Fino al 30 novembre c'è una sola versione al giorno, quella delle 14:30 UTC circa, perché allora scaricavamo una volta sola, la sera. Il file del 12 novembre, delle 09:31 UTC, viene dal progetto di analisi e ha una formattazione diversa (indentata). Dal 2 dicembre salviamo tutte le versioni, ma il 3 dicembre manca quella del mattino: il pc era spento e l'azione programmata non è partita.

## Come vengono raccolti

Il flusso di lavoro [`scarica.yml`](.github/workflows/scarica.yml) parte due volte al giorno, a metà giornata e a fine giornata, ed esegue [`scarica_snapshot.py`](scarica_snapshot.py). Lo script scarica il file dalla fonte (riprovando se non risponde), controlla che contenga degli impianti, legge l'ora di generazione e lo salva se quella versione non c'è già. Scrive anche un log dettagliato, con il confronto con la versione precedente e le anomalie. Quando salva qualcosa, il flusso fa un commit `Snapshot AAAA-MM-GG HH:MM UTC (vN)`. Si può lanciare anche a mano dalla scheda *Actions*.

GitHub avvia i flussi programmati con ritardi anche di ore, quindi qualche versione può mancare. La raccolta di riferimento è quella fatta in locale, più frequente, e da lì si completa questo repository con gli stessi nomi e gli stessi byte.

Per raccogliere i dati in locale basta lanciare lo script:

```
python scarica_snapshot.py --root cartella_dei_giorni
```

Usa solo la libreria standard di Python.

## Come usarli

```
git clone --depth 1 https://github.com/KsandarIV/dati-prezzi-carburanti-roma.git
```

`--depth 1` scarica tutti i giorni senza la cronologia dei commit. Per leggere un giorno con pandas:

```python
import json
from pathlib import Path

import pandas as pd

day = Path("2026/2026-12/2026-12-02")
latest = sorted(day.glob("058091_*.json"))[-1]  # l'ultima versione del giorno

with open(latest, encoding="utf-8") as file:
    stations = pd.json_normalize(json.load(file)["punti"])
```
