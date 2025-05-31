import pandas as pd
import os
import re
import config
from pathlib import Path
from datetime import datetime, date
import csv

def setup_pandas_display_options():
    """Konfiguriert Anzeigeoptionen für pandas."""
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 1000)
    # Optional: Verhindert Kettenzuweisungswarnungen (empfohlen: lieber .copy() verwenden)
    # pd.options.mode.chained_assignment = None

def read_csv_data(file_path, separator=','):
    """Liest eine CSV-Datei mit gegebenem Separator ein und gibt den DataFrame zurück."""
    try:
        return pd.read_csv(file_path, sep=separator)
    except Exception as e:
        print(f"Fehler beim Lesen der Datei {file_path}: {e}")
        return pd.DataFrame()

def clean_price_column(df):
    """Bereinigt die Preis-Spalte."""
    df['Preis'] = df['Preis'].astype(str).str.replace("'", "", regex=False)
    df['Preis'] = pd.to_numeric(df['Preis'], errors='coerce')
    return df

def clean_area_column(df):
    """Bereinigt die Fläche-Spalte."""
    df['Fläche'] = df['Fläche'].astype(str).str.replace(' m2', '', regex=False).str.strip()
    df['Fläche'] = pd.to_numeric(df['Fläche'], errors='coerce')
    return df

def clean_room_column(df):
    """Bereinigt die Zimmer-Spalte."""
    df['Zimmer'] = df['Zimmer'].astype(str).str.replace(',', '.', regex=False).str.strip()
    df['Zimmer'] = pd.to_numeric(df['Zimmer'], errors='coerce')
    return df

def remove_ort_from_adresse(row):
    """Entfernt Ortsnamen und PLZ aus der Adresse."""
    adresse = row['adresse']
    if pd.isna(adresse):
        return adresse
    for col in row.index:
        if col.startswith('ort_') and pd.notna(row[col]):
            adresse = re.sub(r'\b{}\b'.format(re.escape(row[col])), '', adresse, flags=re.IGNORECASE).strip()
    return re.sub(r'\b{}\b'.format(row['plz']), '', adresse).strip().rstrip(',')

def clean_street_name(address):
    """Bereinigt Straßennamen von Sonderzeichen und unerwünschten Wörtern."""
    if pd.isna(address):
        return address
    address = re.sub(r'[\[\]@!?^%$*=()#~]', '', address)
    address = re.sub(r'(?<=\d)\s*(bis|BIS|BiS)\b|\b(bis|BIS|BiS)\s*(?=\d)|\b(bis|BIS|BiS)\b', '', address, flags=re.IGNORECASE)
    address = re.sub(r'(?<=[a-zA-Z])(?=\d)', ' ', address)
    address = address.lower()
    address = address.replace('weg.', 'weg')
    address = address.replace('av.', 'avenue')
    address = address.replace('ch.', 'chemin')
    address = address.replace('str.', 'strasse')
    address = address.replace('strasse.', 'strasse')
    address = re.sub(r'sankt(?=\s*gallerstrasse)', 'st.', address)
    address = re.sub(r'st\.(?=\S)', 'st. ', address)
    address = address.replace(',', '')
    address = re.sub(r'\s+', ' ', address).strip()
    return address

def extract_house_number(street):
    """Extrahiert die Hausnummer aus dem Straßennamen."""
    if pd.isna(street):
        return street
    pattern = r'\b\d+(?:\s?[-/+&]\s?\d+)*\s?[A-Za-z]?\b'
    return ', '.join(re.findall(pattern, street)).replace(' ', '').lower()

def remove_house_number(street):
    """Entfernt die Hausnummer aus dem Straßennamen."""
    if pd.isna(street):
        return street
    pattern = r'\b\d+(?:\s?[-/+&]\s?\d+)*\s?[A-Za-z]?\b'
    return re.sub(pattern, '', street).strip()

def final_clean_up(street):
    """Führt eine endgültige Bereinigung des Straßennamens durch."""
    if pd.isna(street):
        return street
    street = re.sub(r',\s*$', '', street)
    return re.sub(r'\s+', ' ', street).strip()

def expand_orts(grouped):
    """Erweitert Ortsnamen in separaten Spalten basierend auf der PLZ."""
    def expand_row(row):
        for i, ort in enumerate(row['ort']):
            row[f'ort_{i+1}'] = ort
        return row
    return grouped.apply(expand_row, axis=1).drop('ort', axis=1)

def clean_and_prepare_data(df, grouped):
    """Bereinigt und bereitet den DataFrame vor."""
    df = pd.merge(df.rename(columns={'PLZ': 'plz', 'Adresse': 'adresse'}), grouped, on='plz', how='left')
    df['adresse'] = df['adresse'].apply(lambda x: str(x) if pd.notna(x) else x)
    df['bereinigte_adresse'] = df.apply(remove_ort_from_adresse, axis=1)
    df['strasse'] = df['bereinigte_adresse'].apply(clean_street_name)
    df['hausnr'] = df['strasse'].apply(extract_house_number)
    df['strasse'] = df['strasse'].apply(remove_house_number)
    df['strasse'] = df['strasse'].apply(final_clean_up)
    return df

def process_folder(folder: Path):
    """Verarbeitet einen einzelnen Ordner und speichert die bereinigte CSV."""
    ordnername = folder.name
    input_filename = config.INPUT_FILENAME
    output_filename = config.OUTPUT_FILENAME

    immo_csv_path = folder / input_filename
    output_folder = Path(config.OUTPUT_IMMO_BASE_PATH) / ordnername
    output_folder.mkdir(parents=True, exist_ok=True)
    output_csv_path = output_folder / output_filename

    if not immo_csv_path.exists():
        print(f"Eingabedatei für Ordner '{ordnername}' nicht gefunden. Überspringe diesen Ordner.")
        return

    print(f"Verarbeite Ordner: {ordnername}")

    df_immo = read_csv_data(str(immo_csv_path))
    df_plz = read_csv_data(config.PLZ_CSV_PATH, separator=';')
    df_plz.rename(columns={'PLZ': 'plz', 'Ortschaftsname': 'ort'}, inplace=True)
    grouped = df_plz.groupby('plz')['ort'].apply(list).reset_index()
    expanded_plz = expand_orts(grouped)

    df_immo = df_immo.drop_duplicates(subset='Link', keep='first')

    df_immo_clean = clean_and_prepare_data(df_immo, expanded_plz)
    df_immo_clean = clean_price_column(df_immo_clean)
    df_immo_clean = clean_area_column(df_immo_clean)
    df_immo_clean = clean_room_column(df_immo_clean)

    columns_to_keep = ['Link', 'Zimmer', 'Fläche', 'Preis', 'strasse', 'hausnr', 'plz']
    # Erzeuge eine Kopie, um SettingWithCopyWarning zu vermeiden
    df_final = df_immo_clean[columns_to_keep].copy()
    df_final.columns = [col.lower() for col in df_final.columns]

    # Verwende .loc für die Zuweisung neuer Spalten
    df_final.loc[:, 'start'] = ordnername
    df_final.loc[:, 'ende'] = ''

    df_final.to_csv(
    str(output_csv_path),
    index=False,
    encoding='utf-8',
    quotechar="'",         # Setzt das Quote-Zeichen auf Hochkomma
    quoting=csv.QUOTE_ALL  # Schreibt alle Felder in Anführungszeichen
    )
    
    print(f"Bereinigte Daten für '{ordnername}' abgespeichert.")

    median_preis = df_final['preis'].median()
    print(f"Berechneter Medianpreis für '{ordnername}':", median_preis)
    if median_preis > config.MEDIAN_THRESHOLD:
        raise ValueError(f"Fehler: Der Median der Preise für '{ordnername}' liegt über {config.MEDIAN_THRESHOLD}!")

def get_folders_to_process():
    """Ermittelt basierend auf PROCESS_MODE die zu verarbeitenden Ordner."""
    input_base_path = Path(config.INPUT_IMMO_BASE_PATH)
    # Alle Unterordner sammeln
    all_folders = [folder for folder in input_base_path.iterdir() if folder.is_dir()]

    # Sortiere nach Datum (älteste zuerst), fallback auf Name
    try:
        all_folders = sorted(
            all_folders,
            key=lambda f: datetime.strptime(f.name, '%Y-%m-%d')
        )
    except ValueError:
        all_folders = sorted(all_folders, key=lambda f: f.name)

    today_str = date.today().strftime('%Y-%m-%d')

    if config.PROCESS_MODE.lower() == 'daily':
        # Nur den Ordner mit heutigem Datum verarbeiten
        today_folder = input_base_path / today_str
        if today_folder.exists() and today_folder.is_dir():
            print(f"Verarbeite nur den heutigen Ordner: {today_str}")
            return [today_folder]
        else:
            print(f"Heutiger Ordner '{today_str}' nicht gefunden. Keine Verarbeitung.")
            return []

    else:
        # Alle außer dem heutigen Ordner verarbeiten
        folders = [f for f in all_folders if f.name != today_str]
        print("Verarbeite alle Ordner (älteste zuerst), heutiges Datum ausgeschlossen:")
        for folder in folders:
            print(f"  - {folder.name}")
        return folders

def main():
    setup_pandas_display_options()
    folders_to_process = get_folders_to_process()
    for folder in folders_to_process:
        process_folder(folder)

if __name__ == "__main__":
    main()
