"""Scarica lo snapshot dei prezzi dei carburanti di Roma in una cartella con la data di generazione.

Fonte: MIMIT, Osservatorio Prezzi Carburanti, comune di Roma (ISTAT 058091), nella versione
pubblicata da cruscotto-italia.dati.gov.it. Il sito tiene solo l'ultimo file e lo sostituisce
più volte al giorno.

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
5. se la versione c'è già, non fa niente;
6. scrive un log dettagliato, con tre livelli: INFO, ATTENZIONE (qualcosa di strano alla fonte)
   ed ERRORE (non è riuscito a scaricare). Per ogni versione nuova confronta i dati con l'ultima
   salvata (impianti, prezzi e date diversi) e segnala le anomalie.

    python scarica_snapshot.py [--root CARTELLA] [--attempts N] [--pause SECONDI]

Esce con 0 se la versione è stata salvata o c'era già, con 1 se non è riuscito a scaricarla.
Usa solo la libreria standard.
"""
import argparse
import hashlib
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
EXPECTED_HOURS = (9, 14)    # ore UTC in cui la fonte genera il file (10:30 e 15:30 in Italia d'inverno)
MAX_DROP_PERCENT = 5        # calo di impianti oltre il quale segnalo un'anomalia


def log(message, level="INFO"):
    """Scrive una riga con orario, nome dello script e livello, come il log dello script locale."""
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S}  [{NAME}]  {level:<11}{message}", flush=True)


def download(url, attempts, pause):
    """Scarica `url` e restituisce i byte; riprova `attempts` volte a `pause` secondi di distanza."""
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

            with urllib.request.urlopen(request, timeout=120) as response:
                data = response.read()
                log(f"download riuscito al tentativo {attempt} di {attempts}: HTTP {response.status}, {len(data)} byte, "
                    f"Last-Modified del server: {response.headers.get('Last-Modified')}, "
                    f"ETag: {response.headers.get('ETag')}, URL {url}")
                return data
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            status = getattr(error, "code", "nessuna risposta")
            next_step = "ultimo tentativo, rinuncio" if attempt == attempts else f"riprovo tra {pause} secondi"
            log(f"tentativo {attempt} di {attempts} fallito: {type(error).__name__} | HTTP: {status} | {error} | URL {url} | {next_step}", "ATTENZIONE")

            if attempt == attempts:
                raise

            time.sleep(pause)


def read_generated_at(text):
    """Restituisce l'istante di generazione (UTC) scritto nel campo `_generated_at` del file."""
    match = re.search(r'"_generated_at"\s*:\s*"([^"]+)"', text)

    if not match:
        raise ValueError("file senza data di generazione")

    return datetime.fromisoformat(match.group(1)).astimezone(timezone.utc)


def data_hash(text):
    """Impronta (SHA-256, prime 12 cifre) dei soli dati: il testo tra `"punti"` e `"kpi"`, senza
    istante di generazione né indicatori. Due versioni con la stessa impronta hanno gli stessi dati."""
    start = text.find('"punti"')
    end = text.rfind('"kpi"')

    if start < 0 or end <= start:
        return "n/d"

    return hashlib.sha256(text[start:end].encode("utf-8")).hexdigest()[:12]


def compare(previous, current):
    """Confronta impianto per impianto (per id) due versioni già lette dal JSON.

    Restituisce (prezzi diversi, date diverse, nuovi, spariti)."""
    old = {station["id"]: station for station in previous["punti"]}
    seen = set()
    prices = dates = added = 0

    for station in current["punti"]:
        seen.add(station["id"])
        before = old.get(station["id"])

        if before is None:
            added += 1
            continue

        if json.dumps(station.get("prezzi"), sort_keys=True) != json.dumps(before.get("prezzi"), sort_keys=True):
            prices += 1

        if station.get("ultimo_aggiornamento") != before.get("ultimo_aggiornamento"):
            dates += 1

    return prices, dates, added, len(set(old) - seen)


def last_saved(root, exclude=None):
    """Restituisce il file più recente già salvato in `root` (per nome), o None."""
    files = sorted(file for file in Path(root).rglob(f"{FILE_STEM}_*.json") if file.name != exclude)
    return files[-1] if files else None


def save_snapshot(root, data):
    """Salva `data` in `root/AAAA/AAAA-MM/AAAA-MM-GG/058091_AAAA-MM-GG_HHMMZ_vN.json`.

    Il nome ordina i file per giorno e ora; `vN` è il numero d'ordine della versione nel
    giorno (v1, v2...). Se la versione c'è già (stessa ora di generazione), non salva niente.
    Scrive nel log cosa trova e le anomalie.

    Restituisce (generato, impianti, nome, salvato): l'istante di generazione (UTC), il numero
    di impianti, il nome del file e se è stato salvato (True) o c'era già (False).
    """
    text = data.decode("utf-8")
    snapshot = json.loads(text)

    if not snapshot.get("punti"):
        raise ValueError("file senza impianti")

    generated = read_generated_at(text)
    day = generated.date().isoformat()
    version = f"{generated:%Y-%m-%d %H:%M} UTC"
    folder = Path(root) / day[:4] / day[:7] / day
    prefix = f"{FILE_STEM}_{day}_{generated:%H%M}Z_v"
    stations = len(snapshot["punti"])
    fingerprint = data_hash(text)

    log(f"file letto: {stations} impianti, _generated_at {generated:%Y-%m-%d %H:%M:%S} UTC, "
        f"_data_last_modified {snapshot.get('_data_last_modified')}, _etl_version {snapshot.get('_etl_version')}, "
        f"impronta dei dati {fingerprint}")

    #* Stessa ora di generazione: la versione c'è già
    existing = sorted(folder.glob(f"{prefix}*.json"))

    if existing:
        saved_text = existing[0].read_text(encoding="utf-8")
        saved_hash = data_hash(saved_text)

        if saved_hash != fingerprint:
            log(f"stessa versione ({version}) ma dati diversi dal file salvato {existing[0].name} "
                f"(impronta {saved_hash} contro {fingerprint}): la fonte ha sovrascritto il file senza cambiare _generated_at", "ATTENZIONE")

        return generated, stations, existing[0].name, False

    #* Versione nuova: confronto con l'ultima salvata
    previous_file = last_saved(root)
    comparison = "prima versione salvata"
    serious = []
    warnings = []

    if previous_file:
        previous_text = previous_file.read_text(encoding="utf-8")
        previous = json.loads(previous_text)
        previous_stations = len(previous["punti"])
        previous_generated = read_generated_at(previous_text)
        same = data_hash(previous_text) == fingerprint
        prices, dates, added, removed = compare(previous, snapshot)
        delta = stations - previous_stations
        comparison = (f"dati {'IDENTICI alla' if same else 'diversi dalla'} versione precedente ({previous_file.name}), "
                      f"impianti {delta:+d} rispetto alla precedente ({stations} contro {previous_stations}); "
                      f"{prices} impianti con prezzi diversi, {dates} con data di aggiornamento diversa, {added} nuovi, {removed} spariti")

        if previous_stations and -delta / previous_stations * 100 > MAX_DROP_PERCENT:
            serious.append(f"gli impianti sono scesi da {previous_stations} ({previous_file.name}) a {stations} "
                           f"(oltre il {MAX_DROP_PERCENT}%, {removed} spariti): la fonte potrebbe aver perso dei dati")

        if previous_generated > generated:
            serious.append(f"la versione ({version}) è più vecchia dell'ultima salvata ({previous_file.name}, "
                           f"{previous_generated:%Y-%m-%d %H:%M} UTC): la fonte potrebbe essere tornata a un file precedente")

        if previous.get("_etl_version") != snapshot.get("_etl_version"):
            warnings.append(f"è cambiata la versione del software di Cruscotto ({previous.get('_etl_version')} -> "
                            f"{snapshot.get('_etl_version')}): il formato dei dati potrebbe essere cambiato, controlla i campi del file")

    # i prezzi vengono dall'API in tempo reale; se la data dei dati non è il giorno di generazione, probabile ripiego sul file MIMIT "alle 8"
    if snapshot.get("_data_last_modified") and snapshot["_data_last_modified"] != day:
        serious.append(f"la data dei dati (_data_last_modified {snapshot['_data_last_modified']}) è diversa dal giorno di generazione ({day}): "
                       f"Cruscotto potrebbe usare il file MIMIT con un giorno di ritardo")

    if min(abs(generated.hour * 60 + generated.minute - hour * 60 - 30) for hour in EXPECTED_HOURS) > 20:
        warnings.append(f"versione generata alle {generated:%H:%M} UTC, lontana dagli orari previsti "
                        f"({', '.join(f'{hour}:30' for hour in EXPECTED_HOURS)} UTC): Cruscotto ha cambiato orari?")

    number = len(list(folder.glob(f"{FILE_STEM}_{day}_*.json"))) + 1
    file = folder / f"{prefix}{number}.json"
    folder.mkdir(parents=True, exist_ok=True)
    temporary = file.with_suffix(".tmp")
    temporary.write_bytes(data)
    temporary.replace(file)
    log(f"scaricata la versione del {version}: {stations} impianti, file {file.name} salvato in {folder}, "
        f"dati {fingerprint}: {comparison}")

    for text_line in serious + warnings:
        log(text_line, "ATTENZIONE")

    return generated, stations, file.name, True


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=Path(__file__).parent, type=Path, help="cartella dei giorni")
    parser.add_argument("--attempts", default=10, type=int, help="tentativi di download")
    parser.add_argument("--pause", default=300, type=int, help="secondi tra un tentativo e l'altro")
    args = parser.parse_args()
    started = time.time()
    last_saved_file = last_saved(args.root)
    log(f"avvio: ultima versione salvata: {last_saved_file.name if last_saved_file else 'nessuna'}, cartella {args.root}")

    try:
        data = download(URL, args.attempts, args.pause)
        generated, stations, name, saved = save_snapshot(args.root, data)
    except Exception as error:
        log(f"{type(error).__name__} | {error} | URL {URL} | durata fino all'errore {time.time() - started:.0f} secondi", "ERRORE")
        return 1

    version = f"{generated:%Y-%m-%d %H:%M} UTC"

    if saved:
        outcome = f"salvata la versione {version}"
    else:
        outcome = f"nessuna versione nuova salvata (gia' scaricata la versione del {version}, file {name})"

    log(f"fine del controllo: {outcome}, durata {time.time() - started:.0f} secondi")
    return 0


if __name__ == "__main__":
    sys.exit(main())
