import os
import requests
import pandas as pd
import numpy as np
from datetime import datetime
from openpyxl import load_workbook
import subprocess
import time

# Globaler Zähler für API-Anfragen
global_request_count = 0

def change_ip():
    """
    Wechselt die VPN-IP, indem ein zufälliger NordVPN-Server verbunden wird.
    Nutzt den absoluten Pfad zur nordvpn.exe.
    """
    nordvpn_path = r"C:\Program Files\NordVPN\nordvpn.exe"
    if not os.path.exists(nordvpn_path):
        print("NordVPN-Executable nicht gefunden unter:", nordvpn_path, flush=True)
        return

    try:
        result = subprocess.run(
            [nordvpn_path, "--connect"],
            capture_output=True,
            text=True
        )
        print("VPN IP wurde gewechselt. Ausgabe:", result.stdout, flush=True)
        if result.stderr:
            print("Fehlerausgabe:", result.stderr, flush=True)
    except Exception as e:
        print("Fehler beim IP-Wechsel:", e, flush=True)
    print("Warte 30 Sekunden, bis die Verbindung stabil ist...", flush=True)
    time.sleep(30)

def format_departure(departure_str):
    """
    Erwartet z.B. '2025-03-10T08:02:00+0100' und gibt '08:02' zurück.
    """
    if not departure_str:
        return None
    try:
        dt = datetime.strptime(departure_str, "%Y-%m-%dT%H:%M:%S%z")
        return dt.strftime("%H:%M")
    except Exception:
        return departure_str

def format_duration(duration_str):
    """
    Erwartet z.B. '00d00:56:00' und gibt 56 (Minuten) zurück.
    """
    if not duration_str:
        return None
    try:
        days_str, time_str = duration_str.split('d')
        days = int(days_str)
        h, m, s = time_str.split(':')
        hours = int(h)
        minutes = int(m)
        seconds = int(s)
        total_minutes = days * 24 * 60 + hours * 60 + minutes + seconds / 60
        return int(round(total_minutes))
    except Exception:
        return duration_str

def hhmm_to_minutes(hhmm_str):
    """
    Erwartet z.B. '08:02' und gibt die Gesamtminuten (z.B. 482) zurück.
    """
    if not hhmm_str or pd.isnull(hhmm_str):
        return None
    try:
        h, m = hhmm_str.split(':')
        return int(h) * 60 + int(m)
    except Exception:
        return None

def append_df_to_excel(filename, df, sheet_name='Sheet1'):
    """
    Hängt den DataFrame 'df' an das bestehende Excel-Dokument an.
    Falls die Datei nicht existiert, wird sie neu erstellt.
    """
    if not os.path.isfile(filename):
        df.to_excel(filename, sheet_name=sheet_name, index=False)
        return

    wb = load_workbook(filename)
    if sheet_name in wb.sheetnames:
        startrow = wb[sheet_name].max_row
    else:
        startrow = 0

    with pd.ExcelWriter(
        filename, engine='openpyxl', mode='a', if_sheet_exists='overlay'
    ) as writer:
        df.to_excel(
            writer,
            sheet_name=sheet_name,
            startrow=startrow,
            index=False,
            header=(startrow == 0)
        )

def process_row(row, params_common, base_url):
    """
    Verarbeitet eine einzelne Zeile des DataFrames:
    - Initialisiert Spalten für bis zu 10 Verbindungen.
    - Führt, sofern distance_meters >= 500, eine API-Anfrage durch.
    - Bei fehlerhaften API-Antworten wird die IP gewechselt und der Request wiederholt.
    - Berechnet anschließend den Durchschnitt der Dauer sowie die Frequenz.
    """
    global global_request_count

    new_row = row.copy()

    # Initialisiere Spalten für 10 Verbindungen
    for i in range(1, 11):
        new_row[f"departure_{i}"] = None
        new_row[f"duration_{i}"] = None

    # Falls distance < 500, keine ÖV-Anreise
    if new_row["distance_meters"] < 500:
        new_row["oev_anreise"] = "nein"
        return new_row

    new_row["oev_anreise"] = "ja"
    params = params_common.copy()
    params["from"] = new_row["stop_name"]
    params["to"] = new_row["next_haltestelle"]

    print(f"Sende Anfrage für Zeile [{new_row.name}] mit Parametern: {params}", flush=True)

    data = None
    max_retries = 5
    attempt = 0

    while attempt < max_retries:
        # Prüfe, ob ein IP-Wechsel nach 900 Anfragen fällig ist
        if global_request_count > 0 and global_request_count % 900 == 0:
            print(f"{global_request_count} Anfragen erreicht. Wechsle VPN IP...", flush=True)
            change_ip()

        try:
            response = requests.get(base_url, params=params)
        except Exception as e:
            print("Fehler bei Anfrage:", e, flush=True)
            change_ip()
            attempt += 1
            continue

        global_request_count += 1

        if response.status_code != 200:
            print("Fehlerhafte Antwort: Status Code", response.status_code, flush=True)
            change_ip()
            attempt += 1
            continue

        try:
            data = response.json()
        except Exception as e:
            print("Fehler beim Parsen der API-Antwort:", e, flush=True)
            change_ip()
            attempt += 1
            continue

        if "connections" not in data:
            print("Ungültige API-Antwort, 'connections' fehlt.", flush=True)
            change_ip()
            attempt += 1
            continue

        # Erfolgreiche Antwort
        break

    if data is None:
        print("Maximale Versuche erreicht für Zeile:", new_row.name, flush=True)
        return new_row

    connections = data.get("connections", [])
    valid_count = 0
    for conn in connections:
        departure = conn.get("from", {}).get("departure", None)
        if departure and departure.startswith("2025-03-10"):
            duration = conn.get("duration", None)
            if valid_count < 10:
                new_row[f"departure_{valid_count + 1}"] = format_departure(departure)
                new_row[f"duration_{valid_count + 1}"] = format_duration(duration)
                valid_count += 1
            else:
                break

    # Berechne duration_avg (Durchschnitt der gültigen Verbindungsdauern)
    durations = []
    for i in range(1, 11):
        dur = new_row[f"duration_{i}"]
        if dur is not None:
            try:
                durations.append(int(dur))
            except Exception:
                pass
    new_row["duration_avg"] = round(np.mean(durations)) if durations else None

    # Berechne die durchschnittliche Frequenz
    valid_departures = []
    for i in range(1, 11):
        dep = new_row[f"departure_{i}"]
        if dep:
            valid_departures.append(dep)

    if valid_departures:
        dep1 = valid_departures[0]
        last_dep = valid_departures[-1]
        dep1_minutes = hhmm_to_minutes(dep1)
        last_dep_minutes = hhmm_to_minutes(last_dep)
        if dep1_minutes is not None and last_dep_minutes is not None and len(valid_departures) > 1:
            freq = (last_dep_minutes - dep1_minutes) / (len(valid_departures) - 1)
            new_row["frequenz"] = int(round(freq))
        else:
            new_row["frequenz"] = None
    else:
        new_row["frequenz"] = None

    return new_row

def main():
    # Pfad zur CSV
    file_path = os.path.join(
        os.path.dirname(__file__),
        "../../data/externe_daten/distanz_ic_haltestelle.csv"
    )

    if not os.path.exists(file_path):
        print("Fehler: Datei nicht gefunden!", file_path, flush=True)
        exit(1)

    # CSV einlesen
    df = pd.read_csv(file_path, encoding="utf-8")
    df["oev_anreise"] = None

    # Parameter für die API
    base_url = "https://transport.opendata.ch/v1/connections"
    params_common = {
        "date": "2025-03-10",
        "time": "08:00",
        "limit": 10
    }

    # Pfad zur Ergebnisdatei
    output_file_path = os.path.join(
        os.path.dirname(__file__),
        "../../data/bereinigte_daten/oev_anbindung.xlsx"
    )

    # Set für bereits verarbeitete stop_names
    already_processed = set()

    # Falls bereits ein Excel existiert, daraus verarbeitete stop_names einlesen
    if os.path.exists(output_file_path):
        existing_df = pd.read_excel(output_file_path, sheet_name="OEVDaten")
        for idx, row_existing in existing_df.iterrows():
            # Wir speichern nur den stop_name
            already_processed.add(row_existing["stop_name"])

    batch = []
    batch_size = 50
    processed_rows = 0

    for index, row_data in df.iterrows():
        # Überspringen, wenn dieser stop_name bereits vorhanden ist
        if row_data["stop_name"] in already_processed:
            continue

        processed_row = process_row(row_data, params_common, base_url)
        batch.append(processed_row)
        processed_rows += 1

        # Batchweise ins Excel schreiben
        if processed_rows % batch_size == 0:
            batch_df = pd.DataFrame(batch)
            append_df_to_excel(output_file_path, batch_df, sheet_name="OEVDaten")
            print(f"Batch angehängt: {processed_rows} neue Zeilen verarbeitet.", flush=True)
            batch = []

    # Letzten Batch anhängen, falls vorhanden
    if batch:
        batch_df = pd.DataFrame(batch)
        append_df_to_excel(output_file_path, batch_df, sheet_name="OEVDaten")
        print(f"Finaler Batch angehängt: {processed_rows} neue Zeilen verarbeitet.", flush=True)

    print("Ergebnis wurde als Excel gespeichert unter:", output_file_path, flush=True)

if __name__ == '__main__':
    main()
