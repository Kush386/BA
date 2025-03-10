import os
import datetime
import pandas as pd


def create_date_folder():
    """
    Erstellt einen Ordner mit dem heutigen Datum (Format YYYY-MM-DD) im 
    Verzeichnis data/rohdaten/immobilien, falls dieser noch nicht existiert.
    """

    # Heutiges Datum im Format YYYY-MM-DD
    today = datetime.date.today().strftime("%Y-%m-%d")
    
    # Bestimme den Basisordner relativ zu diesem File:
    # utils.py liegt in skripte/scraping, also gehen wir zwei Ebenen nach oben, um zum Projektstamm zu gelangen.
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'rohdaten', 'immobilien'))
    
    # Erstelle den Pfad des Zielordners mit dem heutigen Datum
    date_folder_path = os.path.join(base_dir, today)
    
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
    csv_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'externe_daten', 'swisstopo_ortschaftenverzeichnis_plz.csv'))
    plz_liste = plz_einlesen(csv_path)
    print(plz_liste)