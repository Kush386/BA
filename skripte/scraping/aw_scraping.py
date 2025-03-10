from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
import undetected_chromedriver as uc
import logging
import re
import pandas as pd
import time
import os
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from utils import create_date_folder, plz_einlesen


def init_selenium():
    """Initialisiert den Selenium WebDriver (nur einmal)."""
    options = uc.ChromeOptions()
    options.add_argument("--disable-blink-features")
    options.add_argument("--disable-blink-features=AutomationControlled")
    driver = uc.Chrome(options=options)
    return driver


def scrape_wohnungen_fuer_plz(driver, plz):
    """Scraped Wohnungen für eine bestimmte PLZ und gibt eine Liste der Ergebnisse zurück."""
    url = f'https://www.alle-immobilien.ch/de/mieten/wohnung/in-{plz}/'
    immobilien_liste = []

    try:
        driver.get(url)

        # Dynamisch warten, bis mindestens ein Inserat geladen ist
        WebDriverWait(driver, 10).until(
            EC.presence_of_all_elements_located((By.CLASS_NAME, "search-results__list__item"))
        )

        while True:
            # Warte auf Inserate
            try:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_all_elements_located((By.CLASS_NAME, "search-results__list__item"))
                )
            except TimeoutException:
                print(f"Keine Inserate für PLZ {plz} gefunden.")
                break

            # Inserate extrahieren
            anzeige_liste = driver.find_elements(By.CLASS_NAME, "search-results__list__item")

            for anzeige in anzeige_liste:
                immobilie = extrahiere_daten_aus_anzeige(anzeige)
                immobilie['PLZ'] = plz  # PLZ hinzufügen
                immobilien_liste.append(immobilie)

            # Prüfen, ob es eine nächste Seite gibt
            try:
                next_button = driver.find_element(By.XPATH, "//a[contains(@class, 'pagination__item--next')]")
                driver.execute_script("arguments[0].click();", next_button)  # Workaround für Intercepted Clicks
                time.sleep(2)  # Ladezeit abwarten
            except NoSuchElementException:
                break  # Keine nächste Seite mehr

    except Exception as e:
        logging.error(f'Fehler beim Abrufen der Seite {url}: {e}')

    return immobilien_liste


def extrahiere_daten_aus_anzeige(container):
    immobilie = {}

    try:
        # Titel extrahieren
        titel = container.find_element(By.CLASS_NAME, 'search-results__list__item__meta__title')
        immobilie['Titel'] = titel.text.strip()
    except:
        immobilie['Titel'] = "Titel nicht verfügbar"

    try:
        # Preis extrahieren
        preis = container.find_element(By.CLASS_NAME, 'price-tag__amount')
        immobilie['Preis'] = preis.text.strip()
    except:
        immobilie['Preis'] = "Preis nicht verfügbar"

    try:
        # Adresse & PLZ extrahieren
        adresse_element = container.find_element(By.CLASS_NAME, 'tag__address')
        adresse_text = adresse_element.text.strip()

        # Entferne das "Adresse"-Präfix und formatiere richtig
        adresse_text = adresse_text.replace("Adresse", "").strip()
        adresse_text = " ".join(adresse_text.split("\n")).strip()

        # PLZ mit Regex extrahieren
        plz_match = re.search(r"\b(\d{4})\b", adresse_text)
        immobilie['Adresse'] = adresse_text
        immobilie['PLZ'] = plz_match.group(1) if plz_match else "PLZ nicht gefunden"
    except:
        immobilie['Adresse'] = "Adresse nicht verfügbar"
        immobilie['PLZ'] = "PLZ nicht gefunden"

    try:
        # Fläche extrahieren
        flaeche_element = container.find_element(By.XPATH, ".//div[contains(@class, 'tag-holder') and span[text()='Fläche']]")
        immobilie['Fläche'] = flaeche_element.text.replace("Fläche", "").strip()
    except:
        immobilie['Fläche'] = "Fläche nicht verfügbar"

    try:
        # Zimmeranzahl extrahieren
        zimmer_element = container.find_element(By.XPATH, ".//div[contains(@class, 'tag-holder') and span[text()='Zimmer']]")
        immobilie['Zimmer'] = zimmer_element.text.replace("Zimmer", "").strip()
    except:
        immobilie['Zimmer'] = "Zimmeranzahl nicht verfügbar"

    try:
        # Link zur Detailseite extrahieren
        immobilie['Link'] = container.get_attribute('href') if container else "Link nicht verfügbar"
    except:
        immobilie['Link'] = "Link nicht verfügbar"

    return immobilie


def scrape_und_dynamisch_speichern(plz_liste, output_filename='wohnungen.csv'):
    # Erstelle bzw. erhalte den Ordnerpfad für das heutige Datum
    date_folder = create_date_folder()  
    output_datei = os.path.join(date_folder, output_filename)

    # Prüfe, ob die CSV-Datei bereits existiert
    if os.path.exists(output_datei):
        try:
            df = pd.read_csv(output_datei, dtype={'PLZ': str})
            gespeicherte_plz = set(df['PLZ'].unique())
        except Exception as e:
            print(f"Fehler beim Einlesen der bestehenden Datei {output_datei}: {e}")

    # Falls die Datei noch nicht existiert, erstelle sie mit Header
    if not os.path.exists(output_datei):
        pd.DataFrame(columns=['Titel', 'Preis', 'Adresse', 'PLZ', 'Fläche', 'Zimmer', 'Link'])\
          .to_csv(output_datei, index=False, encoding='utf-8')

    driver = init_selenium()  # Initialisiere den Browser nur einmal


    for plz in plz_liste:
        if plz in gespeicherte_plz:
            print(f"PLZ {plz} wurde bereits verarbeitet. Überspringe...")
            continue

        print(f"Scrape Wohnungen für PLZ: {plz}")
        wohnungen = scrape_wohnungen_fuer_plz(driver, plz)

        if wohnungen:
            df_neu = pd.DataFrame(wohnungen)
            df_neu.to_csv(output_datei, mode='a', header=False, index=False, encoding='utf-8')
            print(f"PLZ {plz} gespeichert: {len(wohnungen)} Wohnungen gefunden.")

        gespeicherte_plz.add(plz)

    driver.quit()  # Browser erst am Ende schließen
    print("Alle PLZ verarbeitet. Scraping abgeschlossen.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    # Daher navigiere zwei Ebenen hoch (zur Projektwurzel) und dann in data/externe_daten
    csv_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'externe_daten', 'swisstopo_ortschaftenverzeichnis_plz.csv'))
    
    # zu scrapende PLZ Liste einlesen
    plz_liste = plz_einlesen(csv_path)

    # Starte das Scraping mit dynamischem Speichern
    scrape_und_dynamisch_speichern(plz_liste)
