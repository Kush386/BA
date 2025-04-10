# config.py

# Pfad zur CSV-Datenquelle
CSV_PATH = "data/bereinigte_daten/immobilien/alle_immo_angereichert.csv"

# Pfad zur JSON-Datei mit den Metadaten
JSON_PATH = "data/meta_daten/abc_einteilung.json"

# Pfad zum speichern der JSON-Datei mit den SHAP-Werten
JSON_OUTPUT_PATH = "data/meta_daten/abc_einteilung_shap.json"

# Pfad zum speichern der Resultaten
RESULT_OUTPUT_PATH = "data/immobilienschätzungen/xgboost/result_5000.csv"

# Encoding-Einstellungen
CSV_ENCODING = "utf-8"
JSON_ENCODING = "utf-8"

# Liste der Feature-Kategorien, die genutzt werden sollen (zunächst nur 'Wohnungsmerkmale')
FEATURE_CATEGORIES = ["Wohnungsmerkmale", "Gemeindemerkmale", "Individuelle_Umgebungsmerkmale"]

# Variablen, die nicht als erklärende Variablen verwendet werden dürfen
EXCLUDE_FEATURES = ["preis", "preis_pro_m2", "strasse", "hausnr", "plz", "gemeindename", "bezirksname",
                    "typologie_3", "typologie_25", "anzahl_privathaushalte",
                    "alter_65_jahre_und_mehr_in_prozent", "alter_0_19_jahre_in_prozent", "siedlungsfläche_in_prozent",
                    "landwirtschafts_fläche_in_prozent", "neu_gebaute_wohnungen_pro_1000_einwohner",
                    "wald_und_gehölze_in_prozent", "unproduktive_fläche_in_prozent", "gesamtfläche_in_km2"
                    "einwohner_veränderung_in_prozent_2010_zu_2019", "durchschnittliche_haushaltsgrösse_in_personen",
                    "gesamtfläche_in_km2"]
