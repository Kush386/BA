# config.py

import os

# PROCESS_MODE: "initial" verarbeitet alle Ordner,
# "daily" nur den neuesten
PROCESS_MODE   = "daily"

# Basis-Pfad, in dem deine Datums-Unterordner liegen
CSV_BASE_PATH  = os.path.abspath(
    os.path.join(os.path.dirname(__file__),
                 '..', '..',
                 'data', 'bereinigte_daten', 'immobilien')
)

# Dateiname in jedem dieser Ordner
CSV_FILENAME   = "wohnungen.csv"

# Name der Tabelle, in die du schreibst und aus der du für KS-Tests liest
KS_TABLE_NAME  = "alle_immo_2025"
