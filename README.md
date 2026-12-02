# Prezzi dei carburanti a Roma: snapshot giornalieri

Un file al giorno con i prezzi dei carburanti di tutti gli impianti del comune di Roma (codice ISTAT 058091), raccolti automaticamente con GitHub Actions.

Questo repository contiene solo i **dati**. L'analisi che li usa è in [analisi-prezzi-carburanti-roma](https://github.com/KsandarIV/analisi-prezzi-carburanti-roma). Gli altri progetti sono nel [portfolio](https://ksandariv.github.io).

## Fonte e licenza

- **Fonte:** [MIMIT, Osservatorio Prezzi Carburanti](https://www.mimit.gov.it/it/open-data/elenco-dataset/carburanti-prezzi-praticati-e-anagrafica-degli-impianti), nella versione per comune pubblicata da `cruscotto-italia.dati.gov.it`.
- **Licenza dei dati:** [IODL 2.0](https://www.dati.gov.it/iodl/2.0/) (Italian Open Data License), che permette di riusare e ridistribuire i dati citando la fonte. Chi li riusa deve citare: *MIMIT, Osservatorio Prezzi Carburanti*.
- I file sono copiati **senza modifiche**, byte per byte, come li pubblica la fonte.

## Cosa c'è

```
2026/11/2026-11-24/058091.json
2026/11/2026-11-25/058091.json
...
2026/12/2026-12-02/058091.json
```

Una cartella per anno, una per mese e una per giorno (con il codice ISTAT del comune nel nome del file). Le cartelle di anno e mese servono a tenere poche voci per cartella: GitHub nella pagina web ne mostra al massimo 1.000.

La cartella del giorno ha la **data di generazione** del file (il campo `_generated_at`), non quella del download. Il sito della fonte tiene solo l'ultimo file e lo sostituisce **due volte al giorno**, finora alle 09:31 e alle 14:31 UTC circa. Di ogni giorno teniamo **l'ultima versione**, quella di fine giornata: un file salvato al mattino viene sostituito da quello del pomeriggio, e la cronologia dei commit conserva anche la versione precedente.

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
- Circa il 13% degli impianti non ha né data né prezzi. Sembra che la fonte tolga i prezzi agli impianti non aggiornati da circa 60 giorni (osservazione, non dichiarata dalla fonte).
- I prezzi possono contenere errori di inserimento (per esempio un prezzo di 0,10 €), che la fonte non corregge. Nel progetto di analisi si trovano le regole per segnalarli.

## Giorni mancanti

| Giorni | Motivo |
|---|---|
| prima del 2026-11-12 e dal 2026-11-13 al 2026-11-23 | non raccolti |
| 2026-12-01 | non scaricato in tempo e perso: la fonte tiene solo l'ultimo file |

Il file del 2026-11-12 viene dal progetto di analisi: è la versione delle 09:31 UTC, in un'altra impaginazione (indentata). Dal 2026-11-24 lo scarico è automatico, e i giorni dal 2026-11-24 al 2026-11-30 sono la versione delle 14:30 UTC circa.

## Come vengono raccolti

Il flusso di lavoro [`scarica.yml`](.github/workflows/scarica.yml) parte cinque volte al giorno (10:17, 12:17, 15:17, 17:17 e 21:17 UTC) ed esegue [`scarica_snapshot.py`](scarica_snapshot.py), che:

1. scarica il file, riprovando se la fonte non risponde;
2. controlla che sia un JSON con degli impianti;
3. legge l'istante di generazione e il giorno a cui appartiene;
4. salva il file se il giorno è nuovo, oppure lo sostituisce se quello scaricato è stato generato dopo quello già presente; altrimenti non fa niente. Se ha cambiato qualcosa, il flusso fa il commit `Snapshot AAAA-MM-GG`.

Parte più volte al giorno, dopo ognuna delle due pubblicazioni: le esecuzioni che non trovano niente di nuovo non fanno niente. Si può lanciare anche a mano dalla scheda *Actions*.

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
import pandas as pd

with open("2026/12/2026-12-02/058091.json", encoding="utf-8") as file:
    stations = pd.json_normalize(json.load(file)["punti"])
```
