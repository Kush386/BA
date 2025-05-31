# config.py

# Basisverzeichnisse (für 2024 und 2025)
BASE_PATHS = [
    "data/rohdaten/immobilien_historie_2024",
    "data/rohdaten/immobilien_historie_2025"
]

# Erlaubte Dateinamen
ALLOWED_FILES = {"mieten_wohnung_bereinigt.csv", "wohnungen.csv"}

# Ausgabepfade für die ersten Verarbeitungsschritte
OUTPUT_INCONSISTENT = "skripte/bereinigung/preisanpassung/20250529_inkonsistente_eintraege.csv"
OUTPUT_MODE_PRICE   = "skripte/bereinigung/preisanpassung/20250529_richtige_eintraege.csv"

# Pfade für den Datenexport
DATENGRUNDLAGE_EXPORT = "data/rohdaten/datengrundlage_datenbank_export/20250529_alle_immo_angereichert.csv"
OUTPUT_ENRICHED       = "data/vorläufige_daten/20250529_alle_immo_angereichert.csv"
