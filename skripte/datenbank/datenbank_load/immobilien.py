import csv
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv
from pathlib import Path
import os
from datetime import datetime
import config

# Pfad zur .env-Datei (eine Ebene oberhalb des aktuellen Skripts)
env_path = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=env_path)

# Auslesen der DB-Parameter aus der .env
host = os.getenv('HOST')
dbname = os.getenv('DBNAME')
user = os.getenv('USER')
password = os.getenv('PASSWORD')
port = os.getenv('PORT')

# Verbindungsparameter für psycopg2
connection_params = {
    'host': host,
    'dbname': dbname,
    'user': user,
    'password': password,
    'port': port
}

def get_folders_to_process():
    """
    Ermittelt basierend auf dem PROCESS_MODE die zu verarbeitenden Ordner.
    Bei "daily" wird nur der Ordner mit dem neuesten Datum (Format: YYYY-MM-DD) ausgewählt.
    Bei "initial" werden alle Ordner in chronologischer Reihenfolge (älteste zuerst) verarbeitet.
    """
    base_path = Path(config.CSV_BASE_PATH)
    all_folders = [folder for folder in base_path.iterdir() if folder.is_dir()]
    
    try:
        # Sortiere die Ordner basierend auf dem Ordnernamen als Datum (Format: YYYY-MM-DD)
        all_folders.sort(key=lambda f: datetime.strptime(f.name, '%Y-%m-%d'))
    except Exception as e:
        print("Fehler beim Sortieren der Ordner nach Datum:", e)
    
    if config.PROCESS_MODE.lower() == 'daily':
        if all_folders:
            latest_folder = all_folders[-1]
            print(f"Verarbeite nur den neuesten Ordner: {latest_folder.name}")
            return [latest_folder]
        else:
            print("Keine Ordner gefunden.")
            return []
    else:
        print("Verarbeite alle Ordner in aufsteigender Reihenfolge (älteste zuerst).")
        return all_folders

def process_csv_file(csv_path: Path):
    """
    Liest die CSV-Datei ein und fügt neue Einträge in die DB ein.
    Es wird zunächst in einem einzigen Query geprüft, welche Links bereits existieren,
    und anschließend werden nur die neuen Datensätze als Batch eingefügt.
    Anschließend wird für alle aktiven Datensätze, die in der aktuellen CSV fehlen,
    das Endedatum (ende) auf das Datum des Ordners gesetzt.
    """
    print(f"Verarbeite CSV-Datei: {csv_path}")

    # CSV-Daten einlesen; utf-8-sig entfernt eventuelle BOM
    with open(csv_path, newline='', encoding="utf-8-sig") as csvfile:
        reader = csv.DictReader(csvfile, delimiter=',', quotechar="'")
        rows = list(reader)

    if not rows:
        print("Keine Daten in der CSV-Datei gefunden.")
        return

    # Alle in der CSV vorhandenen Links sammeln
    csv_links = {row["link"] for row in rows}
    
    # Das Datum des aktuellen Ordners (erwartet als Ordnername im Format YYYY-MM-DD)
    current_date = csv_path.parent.name

    with psycopg2.connect(**connection_params) as conn:
        with conn.cursor() as cur:
            # Bestehende Links aus der DB abfragen (vollqualifizierter Tabellenname)
            cur.execute("SELECT link FROM public.alle_immo_2025 WHERE link = ANY(%s)", (list(csv_links),))
            existing_links = {r[0] for r in cur.fetchall()}

            # Nur neue Zeilen filtern
            new_rows = []
            for row in rows:
                if row["link"] in existing_links:
                    continue  # Dieser Eintrag existiert bereits
                daten = {
                    "link": row["link"],
                    "zimmer": row["zimmer"] if row["zimmer"] != "" else None,
                    "fläche": row["fläche"] if row["fläche"] != "" else None,
                    "preis": row["preis"] if row["preis"] != "" else None,
                    "strasse": row["strasse"],
                    "hausnr": row["hausnr"] if row["hausnr"] != "" else None,
                    "plz": row["plz"] if row["plz"] != "" else None,
                    "start": row.get("start", None),
                    "ende": None
                }
                new_rows.append(daten)

            if new_rows:
                insert_query = """
                INSERT INTO public.alle_immo_2025 
                (link, zimmer, fläche, preis, strasse, hausnr, plz, start, ende)
                VALUES %s
                """
                # Bereite die Werte als Liste von Tupeln vor
                values = [
                    (d["link"], d["zimmer"], d["fläche"], d["preis"], d["strasse"], d["hausnr"], d["plz"], d["start"], d["ende"])
                    for d in new_rows
                ]
                execute_values(cur, insert_query, values)
                print(f"{len(new_rows)} neue Einträge wurden eingefügt.")
            else:
                print("Keine neuen Einträge gefunden.")

            # Aktualisiere alle Datensätze, die in der aktuellen CSV nicht mehr vorhanden sind
            # und noch kein Endedatum besitzen. Hiermit wird das Endedatum auf den Ordnernamen gesetzt.
            update_query = """
            UPDATE public.alle_immo_2025
            SET ende = %s
            WHERE ende IS NULL AND link NOT IN %s
            """
            cur.execute(update_query, (current_date, tuple(csv_links)))
            print(f"{cur.rowcount} Einträge wurden aktualisiert (ende gesetzt).")
        conn.commit()

def main():
    folders = get_folders_to_process()
    for folder in folders:
        csv_file = folder / config.CSV_FILENAME
        if csv_file.exists():
            process_csv_file(csv_file)
        else:
            print(f"CSV-Datei '{config.CSV_FILENAME}' nicht gefunden in Ordner: {folder}")

if __name__ == "__main__":
    main()
