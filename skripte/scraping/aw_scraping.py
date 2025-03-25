from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium_stealth import stealth
from selenium.common.exceptions import NoSuchElementException, TimeoutException
import undetected_chromedriver as uc
from pyvirtualdisplay import Display
import logging
import re
import pandas as pd
import time
import os
from utils import create_date_folder, plz_einlesen
import config


def init_selenium():
    """Initialisiert den Selenium WebDriver unter Verwendung der in config.py definierten Optionen."""
    options = uc.ChromeOptions()
    for opt in config.CHROME_OPTIONS:
        options.add_argument(opt)
    driver = uc.Chrome(options=options)
    
    # Anwenden von selenium-stealth, um Fingerabdrücke zu verschleiern
    stealth(driver,
            languages=["de-DE", "de"],
            vendor="Google Inc.",
            platform="Win32",
            webgl_vendor="Intel Inc.",
            renderer="Intel Iris OpenGL Engine",
            fix_hairline=True)
    
    return driver


def reset_driver(driver):
    # Alle Cookies löschen
    driver.delete_all_cookies()
    # Cache leeren (Chrome-spezifisch über CDP)
    try:
        driver.execute_cdp_cmd('Network.clearBrowserCache', {})
    except Exception as e:
        print("Fehler beim Leeren des Browser-Caches:", e)
    # Local Storage und Session Storage leeren
    driver.execute_script("window.localStorage.clear(); window.sessionStorage.clear();")


def scrape_wohnungen_fuer_plz(driver, plz):
    """Scraped Wohnungen für eine bestimmte PLZ und gibt eine Liste der Ergebnisse zurück."""
    url = config.BASE_URL.format(plz=plz)
    immobilien_liste = []

    try:
        driver.get(url)

        # Dynamisch warten, bis mindestens ein Inserat geladen ist
        WebDriverWait(driver, config.SELENIUM_WAIT_TIMEOUT).until(
            EC.presence_of_all_elements_located((By.CLASS_NAME, config.SELECTORS["listing_item"]))
        )

        while True:
            # Warte auf Inserate
            time.sleep(2)
            try:
                WebDriverWait(driver, config.SELENIUM_WAIT_TIMEOUT).until(
                    EC.presence_of_all_elements_located((By.CLASS_NAME, config.SELECTORS["listing_item"]))
                )
            except TimeoutException:
                print(f"Keine Inserate für PLZ {plz} gefunden.")
                break

            # Inserate extrahieren
            anzeige_liste = driver.find_elements(By.CLASS_NAME, config.SELECTORS["listing_item"])

            for anzeige in anzeige_liste:
                immobilie = extrahiere_daten_aus_anzeige(anzeige)
                immobilie['PLZ'] = plz  # PLZ hinzufügen
                immobilien_liste.append(immobilie)

            # Prüfen, ob es eine nächste Seite gibt
            try:
                next_button = driver.find_element(By.XPATH, config.SELECTORS["next_button"])
                driver.execute_script("arguments[0].click();", next_button)  # Workaround für Intercepted Clicks
                time.sleep(config.PAGE_LOAD_SLEEP_TIME)  # Ladezeit abwarten
            except NoSuchElementException:
                break  # Keine nächste Seite mehr

    except Exception as e:
        logging.error(f'Fehler beim Abrufen der Seite {url}: {e}')

    return immobilien_liste


def extrahiere_daten_aus_anzeige(container):
    immobilie = {}

    try:
        # Titel extrahieren
        titel = container.find_element(By.CLASS_NAME, config.SELECTORS["title"])
        immobilie['Titel'] = titel.text.strip()
    except:
        immobilie['Titel'] = "Titel nicht verfügbar"

    try:
        # Preis extrahieren
        preis = container.find_element(By.CLASS_NAME, config.SELECTORS["price"])
        immobilie['Preis'] = preis.text.strip()
    except:
        immobilie['Preis'] = "Preis nicht verfügbar"

    try:
        # Adresse & PLZ extrahieren
        adresse_element = container.find_element(By.CLASS_NAME, config.SELECTORS["address"])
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
        flaeche_element = container.find_element(By.XPATH, config.SELECTORS["area_xpath"])
        immobilie['Fläche'] = flaeche_element.text.replace("Fläche", "").strip()
    except:
        immobilie['Fläche'] = "Fläche nicht verfügbar"

    try:
        # Zimmeranzahl extrahieren
        zimmer_element = container.find_element(By.XPATH, config.SELECTORS["rooms_xpath"])
        immobilie['Zimmer'] = zimmer_element.text.replace("Zimmer", "").strip()
    except:
        immobilie['Zimmer'] = "Zimmeranzahl nicht verfügbar"

    try:
        # Link zur Detailseite extrahieren
        immobilie['Link'] = container.get_attribute('href') if container else "Link nicht verfügbar"
    except:
        immobilie['Link'] = "Link nicht verfügbar"

    return immobilie


def scrape_und_dynamisch_speichern(plz_liste, output_filename = config.OUTPUT_CSV_PATH):
    # Erstelle bzw. erhalte den Ordnerpfad für das heutige Datum
    date_folder = create_date_folder()  
    output_datei = os.path.join(date_folder, output_filename)

    # Initialisiere gespeicherte_plz als leere Menge
    gespeicherte_plz = set()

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

    # Entferne alle bereits gespeicherten PLZs aus der plz_liste
    plz_liste = [plz for plz in plz_liste if plz not in gespeicherte_plz]

    driver = init_selenium()  # Initialisiere den Browser
    
    for plz in plz_liste:        

        print(f"Scrape Wohnungen für PLZ: {plz}")
        wohnungen = scrape_wohnungen_fuer_plz(driver, plz)
        
        if wohnungen:
            df_neu = pd.DataFrame(wohnungen)
            df_neu.to_csv(output_datei, mode='a', header=False, index=False, encoding='utf-8')
            print(f"PLZ {plz} gespeichert: {len(wohnungen)} Wohnungen gefunden.")

        gespeicherte_plz.add(plz)
        reset_driver(driver)


    print("Alle PLZ verarbeitet. Scraping abgeschlossen.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    display = Display(visible=0, size=(1920,1080))
    display.start()


    # zu scrapende PLZ Liste einlesen
    plz_liste = plz_einlesen(config.PLZ_CSV_PATH)

    # Starte das Scraping mit dynamischem Speichern
    scrape_und_dynamisch_speichern(plz_liste)
