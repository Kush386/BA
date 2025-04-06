import pandas as pd
from sqlalchemy import create_engine
from pathlib import Path
import os
from dotenv import load_dotenv

#########################################################################
# bei lokaler Ausführung Port Mapping benötigt
#########################################################################

# Pfad zur .env-Datei
env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=env_path)

# Auslesen der DB-Parameter aus der .env
host = os.getenv('HOST')
dbname = os.getenv('DBNAME')
user = os.getenv('USER')
password = os.getenv('PASSWORD')
port = os.getenv('PORT')

# SQLAlchemy-Verbindungs-String
connection_string = f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}"
engine = create_engine(connection_string)

# Pfad zur Excel-Datei im Ordner "externe_daten"
excel_file = "data/externe_daten/oev_anbindung.xlsx"

def load_oev_anbindung():
    # 1) Excel-Datei einlesen
    df = pd.read_excel(excel_file)

    # 2) Spaltennamen in Kleinschreibung umwandeln
    df.columns = [col.lower() for col in df.columns]

    # 3) Alle String-Spalten in Kleinschreibung umwandeln
    for col in df.select_dtypes(include=['object']).columns:
        df[col] = df[col].astype(str).str.lower()

    # 4) Bedingte Anpassungen:
    #    a) Wenn oev_anreise == "nein": duration_avg = "wenige minuten fussweg", frequenz = "jederzeit"
    df.loc[df['oev_anreise'] == 'nein', 'duration_avg'] = 'wenige minuten fussweg'
    df.loc[df['oev_anreise'] == 'nein', 'frequenz'] = 'jederzeit'

    #    b) Wenn oev_anreise == "ja" UND duration_avg oder frequenz leer/null:
    #       => "keine option verfügbar"
    #       (wir ersetzen leere Strings zunächst durch NaN, um die Prüfung zu vereinfachen)
    df['duration_avg'] = df['duration_avg'].replace(r'^\s*$', pd.NA, regex=True)
    df['frequenz'] = df['frequenz'].replace(r'^\s*$', pd.NA, regex=True)

    df.loc[(df['oev_anreise'] == 'ja') & (df['duration_avg'].isna()), 'duration_avg'] = 'keine option verfügbar'
    df.loc[(df['oev_anreise'] == 'ja') & (df['frequenz'].isna()), 'frequenz'] = 'keine option verfügbar'

    # 5) Daten in PostgreSQL-Tabelle "oev_anbindung" (Schema public) schreiben
    df.to_sql(
        name="oev_anbindung",
        con=engine,
        schema="public",
        if_exists="replace",  # existierende Tabelle wird überschrieben
        index=False
    )
    print("Tabelle 'oev_anbindung' erfolgreich geladen.")

if __name__ == "__main__":
    load_oev_anbindung()
