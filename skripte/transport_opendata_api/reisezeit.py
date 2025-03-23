import os
import requests
import pandas as pd
import numpy as np
from datetime import datetime
from openpyxl import load_workbook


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
        # writer.sheets wird nicht explizit zugewiesen – dies ist in aktuellen Pandas-Versionen nicht mehr nötig.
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
    - Initialisiert Spalten für bis zu 10 Verbindungen
    - Führt, sofern distance_meters >= 500, eine API-Anfrage durch
      und füllt die Verbindungsdaten, wenn die Abfahrten am 2025-03-10 starten.
    - Berechnet anschließend den Durchschnitt der Dauer sowie die Frequenz.
    """
    new_row = row.copy()

    # Initialisiere Spalten für 10 Verbindungen
    for i in range(1, 11):
        new_row[f"departure_{i}"] = None
        new_row[f"duration_{i}"] = None

    if new_row["distance_meters"] < 500:
        new_row["oev_anreise"] = "nein"
        return new_row

    new_row["oev_anreise"] = "ja"
    params = params_common.copy()
    params["from"] = new_row["stop_name"]
    params["to"] = new_row["next_haltestelle"]

    print(f"Sende Anfrage für Zeile [{new_row.name}] mit Parametern: {params}")
    response = requests.get(base_url, params=params)

    if response.status_code == 200:
        data = response.json()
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
    else:
        print("Fehler bei Anfrage:", response.status_code)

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
    file_path = os.path.join(
        os.path.dirname(__file__),
        "../../data/externe_daten/distanz_ic_haltestelle.csv"
    )

    if not os.path.exists(file_path):
        print("Fehler: Datei nicht gefunden!", file_path)
        exit(1)

    df = pd.read_csv(file_path, encoding="utf-8")
    df["oev_anreise"] = None

    base_url = "https://transport.opendata.ch/v1/connections"
    # base_url = "https://search.ch/fahrplan/api/route.json?"
    params_common = {
        "date": "2025-03-10",
        "time": "08:00",
        "limit": 10
    }

    output_file_path = os.path.join(
        os.path.dirname(__file__),
        "../../data/bereinigte_daten/oev_anbindung.xlsx"
    )
    if os.path.exists(output_file_path):
        os.remove(output_file_path)

    batch = []
    batch_size = 50
    processed_rows = 0

    for index, row in df.iterrows():
        processed_row = process_row(row, params_common, base_url)
        batch.append(processed_row)
        processed_rows += 1

        if processed_rows % batch_size == 0:
            batch_df = pd.DataFrame(batch)
            append_df_to_excel(output_file_path, batch_df, sheet_name="OEVDaten")
            print(f"Batch angehängt: {processed_rows} Zeilen verarbeitet.")
            batch = []

    if batch:
        batch_df = pd.DataFrame(batch)
        append_df_to_excel(output_file_path, batch_df, sheet_name="OEVDaten")
        print(f"Finaler Batch angehängt: {processed_rows} Zeilen verarbeitet.")

    print("Ergebnis wurde als Excel gespeichert unter:", output_file_path)


if __name__ == '__main__':
    main()
