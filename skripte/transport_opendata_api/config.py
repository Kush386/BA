import os

# Basisverzeichnis (relative Pfade basieren auf dem Speicherort dieser Datei)
BASE_DIR = os.path.dirname(__file__)

# Pfade zu den Datenquellen und -zielen
CSV_FILE_PATH = os.path.join(BASE_DIR, "../../data/externe_daten/distanz_ic_haltestelle.csv")
EXCEL_OUTPUT_PATH = os.path.join(BASE_DIR, "../../data/externe_daten/oev_anbindung.xlsx")

# Pfad zur NordVPN-Executable
NORDVPN_PATH = r"C:\Program Files\NordVPN\nordvpn.exe"

# API-Konfiguration
API_BASE_URL = "https://transport.opendata.ch/v1/connections"
API_PARAMS = {
    "date": "2025-03-10",
    "time": "08:00",
    "limit": 10
}

# Weitere Konfigurationsparameter
BATCH_SIZE = 50          # Anzahl Zeilen pro Excel-Batch
VPN_WAIT_TIME = 30       # Wartezeit (in Sekunden) nach einem IP-Wechsel
MAX_RETRIES = 5          # Maximale Anzahl Versuche pro API-Anfrage
