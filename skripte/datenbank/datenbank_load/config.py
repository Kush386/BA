import os

# PROCESS_MODE: "initial" verarbeitet alle Ordner in aufsteigender chronologischer Reihenfolge (älteste zuerst)
# "daily" verarbeitet nur den neuesten Ordner
PROCESS_MODE = "initial"

# Basis-Pfad, in dem die Unterordner mit den CSV-Dateien liegen
CSV_BASE_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..', '..', 'data', 'bereinigte_daten', 'immobilien')
)

# Dateiname der CSV-Datei, die in jedem Ordner erwartet wird
CSV_FILENAME = "wohnungen.csv"
