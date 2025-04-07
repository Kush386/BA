# config.py

# Pfad zur CSV-Datenquelle
CSV_PATH = "data/bereinigte_daten/immobilien/alle_immo_angereichert.csv"

# Pfad zur JSON-Datei mit den Metadaten
JSON_PATH = "data/meta_daten/abc_einteilung.json"

# Pfad zur Ausgabe der JSON-Datei mit den SHAP-Werten
JSON_OUTPUT_PATH = "data/meta_daten/abc_einteilung_shap.json"

# Encoding-Einstellungen
CSV_ENCODING = "utf-8"
JSON_ENCODING = "utf-8"

# Liste der Feature-Kategorien, die genutzt werden sollen (zunächst nur 'Wohnungsmerkmale')
FEATURE_CATEGORIES = ["Wohnungsmerkmale", "Gemeindemerkmale", "Individuelle_Umgebungsmerkmale"]

# Variablen, die nicht als erklärende Variablen verwendet werden dürfen
EXCLUDE_FEATURES_MANUEL = [
    "preis", "preis_pro_m2", "plz", "bezirksname", "typologie_3", "typologie_25",
    "strasse", "hausnr", "gemeindename", "longitude_4326", "latitude_4326", 
    "anzahl_privathaushalte", "wald_und_gehölze_in_prozent", "landwirtschafts_fläche_in_prozent",
    "neu_gebaute_wohnungen_pro_1000_einwohner", "gesamtfläche_in_km2", "unproduktive_fläche_in_prozent",
    "durchschnittliche_haushaltsgrösse_in_personen", "alter_0_19_jahre_in_prozent", "alter_65_jahre_und_mehr_in_prozent",
    "einwohner_veränderung_in_prozent_2010_zu_2019", "anzahl_geschosse", "distanz_schule_m"
]

EXCLUDE_FEATURES = ["preis", "preis_pro_m2", "strasse", "hausnr"]
