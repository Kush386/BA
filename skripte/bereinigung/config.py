import os

# Parameter für den Verarbeitungsmodus:
# "initial" = Alle Ordner werden verarbeitet
# "daily"   = Nur der Ordner mit dem aktuellsten Datum wird verarbeitet
PROCESS_MODE = 'initial'  # oder 'daily'

# Median-Grenze: Wird ein berechneter Median über diesem Wert gefunden, wird ein Fehler ausgelöst.
MEDIAN_THRESHOLD = 2000

# Absoluter Pfad zur Eingabedatei mit den PLZ-Daten
PLZ_CSV_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'externe_daten', 'swisstopo_ortschaftenverzeichnis_plz.csv')
)

# Basis-Pfade für Immobilien-Daten
INPUT_IMMO_BASE_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'rohdaten', 'immobilien')
)
OUTPUT_IMMO_BASE_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'bereinigte_daten', 'immobilien')
)

# Dateinamen für Input und Output
INPUT_FILENAME = "wohnungen.csv"
OUTPUT_FILENAME = "wohnungen.csv"
