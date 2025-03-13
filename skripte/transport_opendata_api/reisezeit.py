import pandas as pd
import os

# Relativer Pfad aus Sicht von `reisezeit.py`
file_path = os.path.join(os.path.dirname(__file__), "../../data/externe_daten/distanz_ic_haltestelle.csv")

# Überprüfen, ob die Datei existiert
if os.path.exists(file_path):
    print("Datei gefunden:", file_path)
    df = pd.read_csv(file_path, encoding="utf-8")
    print(df.head())  # Zeigt die ersten Zeilen der Datei
else:
    print("Fehler: Datei nicht gefunden!", file_path)
