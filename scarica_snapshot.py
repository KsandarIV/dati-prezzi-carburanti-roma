"""Scarica lo snapshot dei prezzi dei carburanti di Roma in una cartella con la data di generazione.

Fonte: MIMIT, Osservatorio Prezzi Carburanti, comune di Roma (ISTAT 058091), nella versione
pubblicata da cruscotto-italia.dati.gov.it. Il sito tiene solo l'ultimo file e lo sostituisce
più volte al giorno: finora alle 09:31 e alle 14:31 UTC circa, e secondo il codice della fonte
anche al mattino presto.

Come funziona:
1. scarica il file, riprovando se la rete o il sito non rispondono;
2. controlla che sia un JSON con degli impianti;
3. legge da `_generated_at` il giorno in cui il file è stato generato: la cartella ha quel
   giorno e non quello del download, così lo script si può lanciare a qualsiasi ora;
4. salva il file così come è arrivato (stessi byte della fonte, senza rielaborarlo) in
   `AAAA/AAAA-MM/AAAA-MM-GG/058091_AAAA-MM-GG_HHMMZ_vN.json`, con l'ora di generazione in UTC e
   il numero della versione del giorno nel nome: ogni versione ha il suo file, e un file già
   salvato non viene mai modificato. Anno, mese e giorno hanno il nome completo, così in ordine
   alfabetico i file si ordinano per mese, poi per giorno e per ora. Le cartelle di anno e mese
   servono a tenere poche voci per cartella, perché GitHub nella pagina web ne mostra al
   massimo 1.000;
5. se la versione c'è già, non fa niente.

    python scarica_snapshot.py [--root CARTELLA] [--attempts N] [--pause SECONDI]

Esce con 0 se la versione è stata salvata o c'era già, con 1 se non è riuscito a scaricarla.
Usa solo la libreria standard.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

URL = "https://cruscotto-italia.dati.gov.it/data/carburanti/058091.json"
FILE_STEM = "058091"
NAME = Path(__file__).name


def log(message):
    """Scrive una riga con orario e nome dello script, come il log dello script locale."""
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S}  [{NAME}]  {message}", flush=True)


def download(url, attempts, pause):
    """Scarica `url` e restituisce i byte; riprova `attempts` volte a `pause` secondi di distanza."""
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

            with urllib.request.urlopen(request, timeout=120) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            status = getattr(error, "code", "nessuna risposta")
            log(f"tentativo {attempt} di {attempts} fallito: {type(error).__name__} | HTTP: {status} | {error}")

            if attempt == attempts:
                raise

            time.sleep(pause)


def read_generated_at(text):
    """Restituisce l'istante di generazione (UTC) scritto nel campo `_generated_at` del file."""
    match = re.search(r'"_generated_at"\s*:\s*"([^"]+)"', text)

    if not match:
        raise ValueError("file senza data di generazione")

    return datetime.fromisoformat(match.group(1)).astimezone(timezone.utc)


def save_snapshot(root, data):
    """Salva `data` in `root/AAAA/AAAA-MM/AAAA-MM-GG/058091_AAAA-MM-GG_HHMMZ_vN.json`.

    Il nome ordina i file per giorno e ora; `vN` è il numero d'ordine della versione nel
    giorno (v1, v2...). Se la versione c'è già (stessa ora di generazione), non salva niente.

    Restituisce (generato, impianti, nome, salvato): l'istante di generazione (UTC), il numero
    di impianti, il nome del file e se è stato salvato (True) o c'era già (False).
    """
    snapshot = json.loads(data)

    if not snapshot.get("punti"):
        raise ValueError("file senza impianti")

    generated = read_generated_at(data.decode("utf-8"))
    day = generated.date().isoformat()
    folder = Path(root) / day[:4] / day[:7] / day
    prefix = f"{FILE_STEM}_{day}_{generated:%H%M}Z_v"
    stations = len(snapshot["punti"])

    #* Stessa ora di generazione: la versione c'è già
    existing = sorted(folder.glob(f"{prefix}*.json"))

    if existing:
        return generated, stations, existing[0].name, False

    number = len(list(folder.glob(f"{FILE_STEM}_{day}_*.json"))) + 1
    file = folder / f"{prefix}{number}.json"
    folder.mkdir(parents=True, exist_ok=True)
    temporary = file.with_suffix(".tmp")
    temporary.write_bytes(data)
    temporary.replace(file)

    return generated, stations, file.name, True


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=Path(__file__).parent, type=Path, help="cartella dei giorni")
    parser.add_argument("--attempts", default=10, type=int, help="tentativi di download")
    parser.add_argument("--pause", default=300, type=int, help="secondi tra un tentativo e l'altro")
    args = parser.parse_args()

    try:
        data = download(URL, args.attempts, args.pause)
        generated, stations, name, saved = save_snapshot(args.root, data)
    except Exception as error:
        log(f"ERRORE: {type(error).__name__} | {error}")
        return 1

    version = f"{generated:%Y-%m-%d %H:%M} UTC"

    if saved:
        log(f"scaricata la versione del {version}: {stations} impianti, file {name}")
    else:
        log(f"gia' scaricata la versione del {version} ({name}): nessuna azione")

    return 0


if __name__ == "__main__":
    sys.exit(main())
