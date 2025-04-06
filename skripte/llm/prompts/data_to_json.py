import json
import pandas as pd
import yaml


# Öffne und lade die YAML-Datei
with open("skripte/llm/config/config.yaml", "r") as file:
    config = yaml.safe_load(file)

# Zugriff auf den Pfad
pfad_bereinigt = config["data"]["bereinigt"]
pfad_abc = config["prompts"]["abc_einteilung"]

# Einlesen der CSV-Datei als DataFrame
df = pd.read_csv(pfad_bereinigt)
# df = df.head(100)

# Einlesen der JSON-Datei
with open(pfad_abc, "r", encoding="utf-8") as json_file:
    data_json = json.load(json_file)


wohnungs_map = data_json["Wohnungsmerkmale"]
gemeinde_map = data_json["Gemeindemerkmale"]
umgebung_map = data_json["Individuelle_Umgebungsmerkmale"]

ergebnis = {}

for idx, row in df.iterrows():
    # Surrogatkey: wir nehmen hier einfach idx+1 und wandeln ihn in String um
    surro_key = str(idx + 1)
    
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
ausgabedatei = config["prompts"]["abc_json"]

with open(ausgabedatei, "w", encoding="utf-8") as f:
    json.dump(ergebnis, f, ensure_ascii=False, indent=4)

print(f"Die JSON-Datei '{ausgabedatei}' wurde erfolgreich erstellt!")
