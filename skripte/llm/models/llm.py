import os
import json
import yaml
import time
import logging
import logging.handlers
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv
from groq import Groq
from skripte.llm.prompts.prompt_manager import build_prompt, call_model



def configure_logging(base_dir, prompt_version, active_model_key):
    """
    Konfiguriert Logging mit RotatingFileHandler (max. 10MB pro Datei, 5 Backups)
    und zusätzlicher Ausgabe auf die Konsole.
    
    Die Log-Datei wird im Ordner 'logging/<Tagesdatum>' abgelegt und
    erhält den Namen '<prompt_version>_<active_model_key>.log'.
    """
    # Erzeuge Tagesordner (z.B. "2025-03-30")
    date_str = datetime.now().strftime("%Y-%m-%d")
    log_dir = os.path.join(base_dir, date_str)
    os.makedirs(log_dir, exist_ok=True)

    # Log-Dateiname entsprechend der Konfiguration
    log_file = os.path.join(log_dir, f"{prompt_version}_{active_model_key}.log")

    # Format für die Log-Ausgaben
    log_formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s')

    # Rotierender FileHandler: max. 10 MB, dann Rotation, bis zu 5 Backups
    file_handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=10*1024*1024, backupCount=5
    )
    file_handler.setFormatter(log_formatter)
    file_handler.setLevel(logging.INFO)

    # Konsolen-Handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_formatter)
    console_handler.setLevel(logging.INFO)

    # Haupt-Logger konfigurieren
    logger = logging.getLogger()  # root logger
    logger.setLevel(logging.INFO)

    # Falls schon Handler vorhanden sind, entfernen wir sie, um doppelte Ausgaben zu vermeiden
    if logger.hasHandlers():
        logger.handlers.clear()

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


def initialize_client(logger):
    """
    Initialisiert den Groq-Client.
    Prüft, ob der GROQ_API_KEY in der Umgebung vorhanden ist.
    """
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        logger.error("Kein GROQ_API_KEY in .env gefunden.")
        return None

    client = Groq(api_key=groq_api_key)
    logger.info("Groq-Client erfolgreich instanziert.")
    return client


def main():
    
    logger.info("=== Starte Skript ===")
    start_time = time.time()

    # -----------------------------
    # Groq-Client initialisieren
    # -----------------------------
    client = initialize_client(logger)
    if client is None:
        return

    # -----------------------------
    # Lade JSON
    # -----------------------------
    with open(pfad_abc_json, "r", encoding="utf-8") as json_file:
        wohnungen_json = json.load(json_file)

    wohnungen_list = list(wohnungen_json.values())
    if not wohnungen_list:
        logger.warning("Keine Wohnungsdaten gefunden.")
        return

    gesamt = len(wohnungen_list)
    wohnungen_list = wohnungen_list[:5]  # Testweise nur 10
    logger.info(f"Verarbeite {len(wohnungen_list)} von insgesamt {gesamt} Wohnungen.")

    # Vorbereiten: Speichern der Antworten
    responses = []

    # -----------------------------
    # Loop für die Prompts
    # -----------------------------
    for idx, wohnung in enumerate(wohnungen_list):
        logger.info(f"[{idx+1}/{len(wohnungen_list)}] Verarbeite Wohnung...")

        # Prompt bauen
        details_prompt = build_prompt(wohnung, prompt_version, include_mietpreis=False)
        task_prompt = einleitung
        final_prompt = f"{task_prompt}\n{details_prompt}"

        # Immobilienschätzung
        respons = call_model(client, final_prompt, llm)

        # Zusammenfassen (Logging)
        logger.info(f"[{idx+1}] Antwort: {respons}")

        # Speichern in einer Liste
        responses.append({
            "key": idx,
            "response": respons
        })

        # Kurze Pause -> Ratelimite berücksichtigen
        time.sleep(time_sleep)

    # response to df
    df = pd.DataFrame(responses, columns=["key", "response"])
    end_time = time.time()
    logger.info(f"=== Skript beendet. Laufzeit: {end_time - start_time:.2f} Sekunden ===")

    return df


if __name__ == "__main__":
    # -----------------------------
    # Lade .env und Config
    # -----------------------------
    env_path = os.path.join(os.path.dirname(__file__), "../../.env")
    load_dotenv(env_path)

    with open("skripte/llm/config/config.yaml", "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    # Extrahiere benötigte Parameter
    pfad_abc_json = config["prompts"]["abc_json"]
    prompt_version = config["settings"]["prompt_version"]
    time_sleep = config["settings"]["sleep_interval"]
    einleitung = config["prompt_templates"]["einleitung"]
    output = config["output"]["response_path"]
    ouput_logging = config["output"]["logging_path"]

    active_model_key = config["settings"]["active_model"]
    llm = config["llms"][active_model_key]

    # -----------------------------
    # Logger konfigurieren
    # -----------------------------
    logger = configure_logging(ouput_logging, prompt_version, active_model_key)

    # -----------------------------
    # Starte prompting
    # -----------------------------  
    df = main()

    if df is not None:
        # Ergebnisse außerhalb der main()-Funktion speichern
        subfolder = os.path.join(output, active_model_key)
        os.makedirs(subfolder, exist_ok=True)
        file_name = os.path.join(subfolder, f"responses_{prompt_version}_{active_model_key}.csv")
        df.to_csv(file_name, index=False, encoding="utf-8")
        print(f"Ergebnisse in {file_name} gespeichert.")

