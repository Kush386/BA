import os
import datetime
import pandas as pd
import config


def create_date_folder():
    """
    Erstellt einen Ordner mit dem heutigen Datum (Format YYYY-MM-DD) im 
    Verzeichnis data/rohdaten/immobilien, falls dieser noch nicht existiert.
    """

    # Heutiges Datum im Format YYYY-MM-DD
    today = datetime.date.today().strftime("%Y-%m-%d")
    
    # Erstelle den Pfad des Zielordners mit dem heutigen Datum
    date_folder_path = os.path.join(config.ROH_DATEN_PATH, today)
    
    # Prüfe, ob der Ordner bereits existiert. Falls nicht, erstelle ihn.
    if not os.path.exists(date_folder_path):
        os.makedirs(date_folder_path)
        print(f"Ordner '{date_folder_path}' wurde erstellt.")
    else:
        print(f"Ordner '{date_folder_path}' existiert bereits.")
    
    return date_folder_path


def plz_einlesen(dateipfad, spaltenname='PLZ'):
    """Liest die PLZ-Liste aus der CSV-Datei, sortiert sie und gibt sie als Liste zurück."""
    try:
        df = pd.read_csv(dateipfad, delimiter=';', dtype={spaltenname: str})
        plz_liste = sorted(df[spaltenname].unique().tolist())  # Sortieren der PLZ-Liste
        return plz_liste
    except Exception as e:
        print(f"Fehler beim Einlesen der Datei {dateipfad}: {e}")
        return []


if __name__ == "__main__":
    create_date_folder()

    # testen ob die Funktion korrekt die Liste einliest
    # plz_liste = plz_einlesen(config.PLZ_CSV_PATH)
    # print(plz_liste)