#!/usr/bin/env python3
# immobilien.py

import csv
import os
from pathlib import Path
from datetime import datetime, timedelta
import numpy as np
import psycopg2
from psycopg2.extras import execute_values
from scipy.stats import ks_2samp

from dotenv import load_dotenv
import config

# 1) .env laden
env_path = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(env_path)

# 2) DB-Verbindungsparameter
conn_params = {
    'host':     os.getenv('HOST'),
    'dbname':   os.getenv('DBNAME'),
    'user':     os.getenv('USER'),
    'password': os.getenv('PASSWORD'),
    'port':     os.getenv('PORT'),
}

# 3) Test-Tabelle
TABLE = f"public.{config.KS_TABLE_NAME}"

# 4) Skript-Ordner & zentrale Log-Datei
SCRIPT_DIR = Path(__file__).parent
LOG_FILE   = SCRIPT_DIR / "ks_failures.log"


def get_folders_to_process():
    base = Path(config.CSV_BASE_PATH)
    folders = sorted(
        (d for d in base.iterdir() if d.is_dir()),
        key=lambda d: datetime.strptime(d.name, '%Y-%m-%d')
    )
    if config.PROCESS_MODE.lower() == 'daily':
        return [folders[-1]] if folders else []
    return folders


def fetch_historical(cur, column, low, high, start_date):
    cur.execute(f"""
        SELECT {column}::float
          FROM {TABLE}
         WHERE start  <  %s::date
           AND start >= %s::date - INTERVAL '14 days'
           AND zimmer   IS NOT NULL
           AND fläche   IS NOT NULL
           AND preis    IS NOT NULL
           AND strasse <> ''
           AND {column} IS NOT NULL
           AND {column} > %s
           AND {column} < %s
    """, (start_date, start_date, low, high))
    return [row[0] for row in cur.fetchall()]


def log_failure(folder_date: str, failure_details: str, mismatches: dict, num_inserted: int):
    """
    Schreibt eine Zeile in die zentrale Log-Datei mit:
    Zeitstempel | Ordner | Inserts | KS-Fehlerdetails | Mismatch-Zählungen
    """
    timestamp    = datetime.now().isoformat(sep=' ', timespec='seconds')
    mismatch_str = ", ".join(f"{col}={cnt}" for col, cnt in mismatches.items())
    with open(LOG_FILE, 'a', encoding='utf-8') as fh:
        fh.write(
            f"{timestamp} | Ordner {folder_date} | Inserts: {num_inserted} | "
            f"{failure_details} | Mismatches: {mismatch_str}\n"
        )


def process_csv_file(csv_path: Path):
    print(f"→ Verarbeite: {csv_path}")
    folder_date = csv_path.parent.name  # z.B. "2025-05-12"

    # CSV heute einlesen
    with open(csv_path, encoding="utf-8-sig", newline='') as fh:
        today_rows = list(csv.DictReader(fh, delimiter=',', quotechar="'"))

    if not today_rows:
        print("  (leer)")
        return

    # 1) Parsen: immer folder_date als start, ende=None
    parsed = []
    for r in today_rows:
        parsed.append({
            'link':    r['link'],
            'zimmer':  float(r['zimmer']) if r['zimmer'] else None,
            'fläche':  float(r['fläche']) if r['fläche'] else None,
            'preis':   float(r['preis'])  if r['preis']  else None,
            'strasse': r['strasse'],
            'hausnr':  r['hausnr'] or None,
            'plz':     r['plz']    or None,
            'start':   folder_date,
            'ende':    None
        })

    links = [r['link'] for r in parsed]

    # 2) Mismatch-Zählung vs. gestern
    mismatches = {'preis': 0, 'zimmer': 0, 'fläche': 0}
    try:
        prev_date = (datetime.strptime(folder_date, '%Y-%m-%d') - timedelta(days=1)) \
                    .strftime('%Y-%m-%d')
        prev_csv = Path(config.CSV_BASE_PATH) / prev_date / config.CSV_FILENAME
        if prev_csv.exists():
            with open(prev_csv, encoding="utf-8-sig", newline='') as fh:
                prev_rows = list(csv.DictReader(fh, delimiter=',', quotechar="'"))
            prev_map = {
                pr['link']: {
                    'preis':  float(pr['preis'])  if pr['preis']  else None,
                    'zimmer': float(pr['zimmer']) if pr['zimmer'] else None,
                    'fläche': float(pr['fläche']) if pr['fläche'] else None,
                } for pr in prev_rows
            }
            for r in parsed:
                pm = prev_map.get(r['link'])
                if pm:
                    for col in mismatches:
                        if r[col] is not None and pm[col] is not None and r[col] != pm[col]:
                            mismatches[col] += 1
    except Exception:
        pass  # fehlerfrei ignorieren

    # 3) DB-Connection und KS-Tests
    with psycopg2.connect(**conn_params) as conn:
        with conn.cursor() as cur:
            # a) Existierende Links abfragen
            cur.execute(f"SELECT link FROM {TABLE} WHERE link = ANY(%s)", (links,))
            existing = {row[0] for row in cur.fetchall()}

            # b) Nur neue Zeilen
            new_rows = [r for r in parsed if r['link'] not in existing]
            if not new_rows:
                print("  Keine neuen Einträge.")
                return

            failures = []

            # c) Vollständige Einträge für KS-Test
            valid_rows = [
                r for r in new_rows
                if r['zimmer'] is not None
                and r['fläche'] is not None
                and r['preis'] is not None
                and r['strasse']
            ]
            if len(valid_rows) < 2:
                failures.append("<2 vollständige Einträge")

            # d) Historische Gesamtzahl im 14-Tage-Fenster
            cur.execute(f"""
                SELECT COUNT(*) FROM {TABLE}
                 WHERE start < %s::date
                   AND start >= %s::date - INTERVAL '14 days'
            """, (folder_date, folder_date))
            hist_count = cur.fetchone()[0]
            if hist_count < 14:
                failures.append(f"Nur {hist_count} historische Einträge (<14)")

            # e) KS-Tests, falls genug Daten
            if hist_count >= 14 and len(valid_rows) >= 2:
                attributes = [
                    ('preis',  300, 8000),
                    ('zimmer', 0.5,    8),
                    ('fläche', 12,   500),
                ]
                for col, low, high in attributes:
                    new_vals  = [r[col] for r in valid_rows  if low < r[col] < high]
                    hist_vals = fetch_historical(cur, col, low, high, folder_date)
                    n_new, n_hist = len(new_vals), len(hist_vals)
                    if n_new < 2 or n_hist < 2:
                        failures.append(f"{col}: n_new={n_new}, n_hist={n_hist} (<2)")
                        continue

                    stat, p = ks_2samp(new_vals, hist_vals)
                    if p < 0.001:
                        failures.append(
                            f"{col}: p={p:.4f}, D={stat:.4f}, "
                            f"n_new={n_new}, mean_new={np.mean(new_vals):.2f}, med_new={np.median(new_vals):.2f}, "
                            f"n_hist={n_hist}, mean_hist={np.mean(hist_vals):.2f}, med_hist={np.median(hist_vals):.2f}"
                        )

            # f) Einfügen aller neuen Zeilen (immer)
            insert_sql = f"""
                INSERT INTO {TABLE}
                  (link, zimmer, fläche, preis,
                   strasse, hausnr, plz,
                   start,   ende)
                VALUES %s
            """
            values = [
                (r['link'], r['zimmer'], r['fläche'], r['preis'],
                 r['strasse'], r['hausnr'], r['plz'],
                 r['start'],   r['ende'])
                for r in new_rows
            ]
            execute_values(cur, insert_sql, values)
            num_inserted = len(new_rows)
            print(f"  {num_inserted} Einträge eingefügt.")

            # g) Update 'ende'
            cur.execute(f"""
                UPDATE {TABLE}
                   SET ende = %s
                 WHERE ende IS NULL
                   AND link NOT IN %s
            """, (folder_date, tuple(links)))
            print(f"  {cur.rowcount} Einträge aktualisiert.")

        conn.commit()

    # 4) Loggen, falls Fehler aufgetreten
    if failures:
        detail_str = " | ".join(failures)
        log_failure(folder_date, detail_str, mismatches, num_inserted)
        print(f"  KS-Anomalien + Mismatches protokolliert in {LOG_FILE.name}")


def main():
    for folder in get_folders_to_process():
        csv_file = folder / config.CSV_FILENAME
        if csv_file.exists():
            process_csv_file(csv_file)
        else:
            print(f"  Datei fehlt: {csv_file}")


if __name__ == '__main__':
    main()
