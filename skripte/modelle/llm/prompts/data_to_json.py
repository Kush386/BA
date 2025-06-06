import json
import pandas as pd
import yaml

# Öffne und lade die YAML-Datei
with open("skripte/modelle/llm/config.yaml", "r") as file:
    config = yaml.safe_load(file)

# Zugriff auf den Pfad
# pfad_bereinigt = config["data"]["bereinigt"]
pfad_bereinigt = config["data"]["bereinigt_20250529"] 
pfad_abc = config["prompts"]["abc_einteilung"]

# Einlesen der CSV-Datei als DataFrame
df = pd.read_csv(pfad_bereinigt)

# Einlesen der JSON-Datei
with open(pfad_abc, "r", encoding="utf-8") as json_file:
    data_json = json.load(json_file)

wohnungs_map = data_json["Wohnungsmerkmale"]
gemeinde_map = data_json["Gemeindemerkmale"]
umgebung_map = data_json["Individuelle_Umgebungsmerkmale"]

ergebnis = {}

for index, row in df.iterrows():

    # Verwende den Wert aus der neuen Spalte als Surrogatkey
    surro_key = str(row["surrogate_id"])
    
    # Strukturgerüst anlegen
    ergebnis[surro_key] = {
        "Wohnungsmerkmale": {},
        "Gemeindemerkmale": {},
        "Individuelle_Umgebungsmerkmale": {}
    }
    
    # -----------------------------
    # Wohnungsmerkmale füllen
    # -----------------------------
    for spaltenname_csv, anzeige_text in wohnungs_map.items():
        if spaltenname_csv in df.columns:
            wert = row[spaltenname_csv]
            # Falls der Wert leer oder NaN ist, kann man hier ggf. None verwenden:
            if pd.isna(wert):
                wert = None
            ergebnis[surro_key]["Wohnungsmerkmale"][anzeige_text] = wert
    
    # -----------------------------
    # Gemeindemerkmale füllen
    # -----------------------------
    for spaltenname_csv, anzeige_text in gemeinde_map.items():
        if spaltenname_csv in df.columns:
            wert = row[spaltenname_csv]
            if pd.isna(wert):
                wert = None
            ergebnis[surro_key]["Gemeindemerkmale"][anzeige_text] = wert

    # -----------------------------
    # Individuelle Umgebungsmerkmale füllen
    # -----------------------------
    for spaltenname_csv, anzeige_text in umgebung_map.items():
        if spaltenname_csv in df.columns:
            wert = row[spaltenname_csv]
            if pd.isna(wert):
                wert = None
            ergebnis[surro_key]["Individuelle_Umgebungsmerkmale"][anzeige_text] = wert

# --------------------------------------------------------------------
# 6) Das Ergebnis-Dictionary als JSON speichern
# --------------------------------------------------------------------

# Pfad zur Ausgabedatei aus der YAML-Konfiguration
ausgabedatei = config["prompts"]["abc_json_20250529"]

with open(ausgabedatei, "w", encoding="utf-8") as f:
    json.dump(ergebnis, f, ensure_ascii=False, indent=4)

print(f"Die JSON-Datei '{ausgabedatei}' wurde erfolgreich erstellt!")
