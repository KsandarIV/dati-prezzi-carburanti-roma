"""Scarica lo snapshot dei prezzi dei carburanti di Roma in una cartella con la data di generazione.

Fonte: MIMIT, Osservatorio Prezzi Carburanti, comune di Roma (ISTAT 058091), nella versione
pubblicata da cruscotto-italia.dati.gov.it. Il sito tiene solo l'ultimo file e lo sostituisce
più volte al giorno: finora alle 09:31 e alle 14:31 UTC circa.

Come funziona:
1. scarica il file, riprovando se la rete o il sito non rispondono;
2. controlla che sia un JSON con degli impianti;
3. legge da `_generated_at` il giorno in cui il file è stato generato: la cartella ha quel
   giorno e non quello del download, così lo script si può lanciare a qualsiasi ora;
4. salva il file così come è arrivato (stessi byte della fonte, senza rielaborarlo) in
   `AAAA/MM/AAAA-MM-GG/058091.json`: le cartelle di anno e mese servono a tenere poche voci per
   cartella, perché GitHub nella pagina web ne mostra al massimo 1.000;
5. se il file di quel giorno esiste già, lo sostituisce solo se quello scaricato è stato
   generato dopo: di ogni giorno resta l'ultima versione, quella di fine giornata.

    python scarica_snapshot.py [--root CARTELLA] [--attempts N] [--pause SECONDI]

Esce con 0 se il giorno è stato salvato, aggiornato o c'era già, con 1 se non è riuscito a
scaricarlo. Usa solo la libreria standard.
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
FILE_NAME = "058091.json"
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
    """Salva `data` in `root/AAAA/MM/AAAA-MM-GG/058091.json`.

    Restituisce (giorno, impianti, azione, generato): l'azione è "salvato" (giorno nuovo),
    "aggiornato" (sostituita una versione più vecchia dello stesso giorno) o "presente" (c'era
    già una versione uguale o più recente); l'ultimo valore è l'istante di generazione trovato
    nel file già presente, se c'era.
    """
    snapshot = json.loads(data)

    if not snapshot.get("punti"):
        raise ValueError("file senza impianti")

    generated = read_generated_at(data.decode("utf-8"))
    day = generated.date().isoformat()
    file = Path(root) / day[:4] / day[5:7] / day / FILE_NAME
    stations = len(snapshot["punti"])
    action, previous = "salvato", None

    if file.exists():
        previous = read_generated_at(file.read_text(encoding="utf-8"))
        action = "aggiornato" if generated > previous else "presente"

        if action == "presente":
            return day, stations, action, previous

    file.parent.mkdir(parents=True, exist_ok=True)
    temporary = file.with_suffix(".tmp")
    temporary.write_bytes(data)
    temporary.replace(file)

    return day, stations, action, previous


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=Path(__file__).parent, type=Path, help="cartella dei giorni")
    parser.add_argument("--attempts", default=10, type=int, help="tentativi di download")
    parser.add_argument("--pause", default=300, type=int, help="secondi tra un tentativo e l'altro")
    args = parser.parse_args()

    try:
        data = download(URL, args.attempts, args.pause)
        day, stations, action, previous = save_snapshot(args.root, data)
    except Exception as error:
        log(f"ERRORE: {type(error).__name__} | {error}")
        return 1

    if action == "salvato":
        log(f"scaricato {day}: {stations} impianti")
    elif action == "aggiornato":
        log(f"aggiornato {day}: {stations} impianti, versione piu' recente della precedente ({previous:%H:%M} UTC)")
    else:
        log(f"gia' scaricato il dataset del {day} (versione delle {previous:%H:%M} UTC): nessuna azione")

    return 0


if __name__ == "__main__":
    sys.exit(main())
