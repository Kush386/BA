import os
import json
import yaml
import time
import logging
import logging.handlers
import pandas as pd
from functools import reduce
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
    date_str = datetime.now().strftime("%Y-%m-%d")
    log_dir = os.path.join(base_dir, date_str)
    os.makedirs(log_dir, exist_ok=True)

    log_file = os.path.join(log_dir, f"{prompt_version}_{active_model_key}.log")
    log_formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s')

    file_handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=10*1024*1024, backupCount=5
    )
    file_handler.setFormatter(log_formatter)
    file_handler.setLevel(logging.INFO)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_formatter)
    console_handler.setLevel(logging.INFO)

    logger = logging.getLogger()  # root logger
    logger.setLevel(logging.INFO)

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
    # .env laden und Config lesen
    load_dotenv(pfad_env)
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        logger.error("Kein GROQ_API_KEY in .env gefunden.")
        return None

    try:
        client = Groq(api_key=groq_api_key)
    except Exception as e:
        logger.error(f"Groq-Client instantiation failed: {e}")
        return None
    
    logger.info("Groq-Client erfolgreich instanziert.")
    return client


def run_prompting(client, logger, active_model_key):
    """
    Führt den Prompt-Prozess durch:
    1) JSON laden
    2) Prompt pro Wohnung bauen und LLM-Aufruf
    3) Responses in einem DataFrame zurückgeben
    """
    start_time = time.time()
    logger.info(f"Prompting mit LLM: {active_model_key}")

    responses = []
    for idx, wohnung in enumerate(wohnungen_list):
        logger.info(f"[{idx+1}/{len(wohnungen_list)}] Verarbeite Wohnung...")

        details_prompt = build_prompt(wohnung, prompt_version, include_mietpreis=False)
        final_prompt = f"{einleitung}\n{details_prompt}"

        respons = call_model(client, final_prompt, llm_settings, active_model_key)
        logger.info(f"[{idx+1}] Antwort: {respons}")

        responses.append({
            "key": idx,  # Oder den tatsächlichen Key aus der Wohnung, falls vorhanden
            "response": respons
        })

        time.sleep(time_sleep)

    df = pd.DataFrame(responses, columns=["key", "response"])
    end_time = time.time()
    logger.info(f"=== Skript beendet. Laufzeit: {end_time - start_time:.2f} Sekunden ===")
    return df


def main(active_model_key):
    """
    Führt das Skript für ein gegebenes Modell aus und gibt das Ergebnis-DataFrame zurück.
    """
    # Logger konfigurieren
    logger = configure_logging(ouput_logging, prompt_version, active_model_key)
    
    # Groq-Client initialisieren
    client = initialize_client(logger)
    if client is None:
        return pd.DataFrame()

    # Prompting durchführen
    df = run_prompting(client, logger, active_model_key)

    # Spalte 'response' umbenennen, damit ersichtlich ist, zu welchem Modell sie gehört
    df.rename(columns={"response": active_model_key}, inplace=True)
    
    return df


if __name__ == "__main__":

    # Config Einstellungen laden
    with open("skripte/llm/config/config.yaml", "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)
        # Basic config Einstellungen
        einleitung = config["prompt_templates"]["einleitung"]
        llm_settings = config["llm_settings"]
        time_sleep = config["settings"]["sleep_interval"]
        # Einlesen von Daten und env Datei
        pfad_abc_json = config["prompts"]["abc_json"]
        pfad_env = config["env"]
        # Prompt Version (abc) und anzahl Prompts
        prompt_version = config["settings"]["prompt_version"]
        active_run = config["active_experiment"]
        num_runs = config["runs"][active_run]
        # Output Pfade
        output = config["output"]["response_path"]
        ouput_logging = config["output"]["logging_path"]

    # Daten einlesen
    with open(pfad_abc_json, "r", encoding="utf-8") as json_file:
        wohnungen_json = json.load(json_file)
        wohnungen_list = list(wohnungen_json.values())
        wohnungen_list = wohnungen_list[:num_runs]  

    # Alle Modelle nacheinander durchlaufen
    all_dfs = []
    for model in config["models"]:
        df_model = main(model["name"])
        if not df_model.empty:
            all_dfs.append(df_model)
    
    # Ergebnisse in einem DataFrame zusammenführen:
    if all_dfs:
        # Mehrere DataFrames auf "key" left-joinen
        final_df = reduce(
            lambda left, right: pd.merge(left, right, on="key", how="left"),
            all_dfs
        )

        # Create a new folder inside the "llm" directory with the name from active_run
        new_folder = os.path.join(config["output"]["response_path"], active_run)
        os.makedirs(new_folder, exist_ok=True)

        # Beispiel: Gesamtergebnis als CSV speichern
        prompt_version = config["settings"]["prompt_version"]
        file_name = os.path.join(new_folder, f"responses_all_models_{prompt_version}.csv")
        final_df.to_csv(file_name, index=False, encoding="utf-8")

    else:
        print("Keine Datenframes vorhanden oder alle Durchläufe fehlgeschlagen.")
