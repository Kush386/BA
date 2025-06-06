# config.py

import os

# =====================
# Dateipfade & URLs
# =====================

# Eingabedatei mit den PLZ
PLZ_CSV_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'externe_daten', 'swisstopo_ortschaftenverzeichnis_plz.csv'))
# Speicherort von gescrapten Rohdaten
ROH_DATEN_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'rohdaten', 'immobilien'))
# Ausgabedatei für die gefundenen Wohnungen
OUTPUT_CSV_PATH = 'wohnungen.csv'

# Basis-URL-Template für das Scraping (Platzhalter {plz} wird ersetzt)
BASE_URL = 'https://www.alle-immobilien.ch/de/mieten/wohnung/in-{plz}/'


# =====================
# Selenium & Wartezeiten
# =====================

# Wartezeit, bis Elemente (z.B. Inserate) geladen werden
SELENIUM_WAIT_TIMEOUT = 10  # Sekunden

# Zeit, die nach dem Klick auf "Nächste Seite" gewartet wird, um das Laden abzuwarten
PAGE_LOAD_SLEEP_TIME = 2  # Sekunden


# =====================
# Browser-Einstellungen
# =====================

ENVIRONMENT ="laptop"

# Umgebungsabhängige Optionen für den undetected_chromedriver
if ENVIRONMENT == "laptop":
    CHROME_OPTIONS = [
        "--disable-blink-features",
        "--disable-blink-features=AutomationControlled"
        "--incognito"
        "--disable-application-cache"
        "--disk-cache-size=0"
    ]

elif ENVIRONMENT == "server":
    CHROME_OPTIONS = [
        "--headless",            # Kopflose Ausführung für Server
        "--disable-gpu",
        "--no-sandbox",
        "--disable-blink-features",
        "--disable-blink-features=AutomationControlled"
    ]
else:
    CHROME_OPTIONS = []


# =====================
# Selektoren
# =====================

# CSS- bzw. XPath-Selektoren, die beim Scraping verwendet werden
SELECTORS = {
    "listing_item": "search-results__list__item",
    "title": "search-results__list__item__meta__title",
    "price": "price-tag__amount",
    "address": "tag__address",
    "area_xpath": ".//div[contains(@class, 'tag-holder') and span[text()='Fläche']]",
    "rooms_xpath": ".//div[contains(@class, 'tag-holder') and span[text()='Zimmer']]",
    "next_button": "//a[contains(@class, 'pagination__item--next')]"
}

