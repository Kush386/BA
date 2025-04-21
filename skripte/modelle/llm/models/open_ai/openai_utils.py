import json
import yaml
import pandas as pd
import os
import logging
import logging.handlers
from openai import OpenAI
# from llama_cpp import Llama   # Auskommentiert, weil die nur auf dem Server installiert library ist
from dotenv import load_dotenv
from datetime import datetime
from functools import lru_cache
from pathlib import Path


def build_prompt(wohnung: dict, scope: str, include_mietpreis: bool = True) -> str:
    """
    Erzeugt ein JSON (Dictionary) basierend auf den gewünschten Merkmalen ('a', 'ab', 'abc').
    
    wohnung: dict - Ein einzelner Eintrag aus deinem JSON (z.B. wohnungen_json[0])
    scope: str    - Kann 'a', 'ab' oder 'abc' sein. 
                    'a': nur Wohnungsmerkmale
                    'ab': Wohnungs- + Gemeindemerkmale
                    'abc': Wohnungs- + Gemeinde- + Umgebungsmerkmale
    include_mietpreis: bool - Wenn True, werden die Felder "Mietpreis in CHF" und 
                    "Mietpreis pro Quadratmeter Wohnfläche in CHF" im Prompt enthalten.
                    Andernfalls (False) werden sie entfernt.
    
    Returns: dict - Aufbereitetes JSON, das die gewünschten Merkmale enthält.
    """
    
    scope_map = {
        "a":   ["Wohnungsmerkmale"],
        "ab":  ["Wohnungsmerkmale", "Gemeindemerkmale"],
        "abc": ["Wohnungsmerkmale", "Gemeindemerkmale", "Individuelle_Umgebungsmerkmale"]
    }
    
    sections_to_include = scope_map.get(scope, [])
    removal_keys = set() if include_mietpreis else {"Mietpreis CHF"}
    
    prompt_json = {}
    for section in sections_to_include:
        if section in wohnung:
            prompt_json[section] = {key: value for key, value in wohnung[section].items() if key not in removal_keys}
    
    return json.dumps(prompt_json, ensure_ascii=False, indent=2)


def get_client(env_path: str) -> object:
    """
    erstellt den OpenAI Client

    Args:
        env_path (str): Pfad zur .env-Datei. Nur für openai relevant.
    Returns:
        object: Ein OpenAI-Client (openai.OpenAI)^
    Raises:
        EnvironmentError: Wenn API-Key nicht gefunden wird).

    """
    if env_path:
        load_dotenv(env_path)

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise EnvironmentError("OPENAI_API_KEY nicht in der Umgebung gefunden")
    
    return OpenAI(api_key=api_key)


def call_openai(client, instruction: str, prompt: dict, model_conf: dict, model_key: str) -> str:
    """
    Führt den Aufruf an das entsprechende LLM durch und gibt die Antwort zurück.
    """

    params = {k: v for k, v in model_conf.items() if k != 'messages'}
    raw_messages = model_conf.get('messages') or []

    messages = [
        {
            'role': msg['role'],
            'content': msg['content'].format(instruction=instruction, prompt=prompt)
        }
        for msg in raw_messages
        ]

    completion = client.chat.completions.create(
        model = model_key,
        **params,
        messages=messages,
    )

    return completion.choices[0].message.content


def configure_logging(base_dir: str, prompt_version: str, model_key: str) -> logging.Logger:
    """
    Configure logging with a RotatingFileHandler (max. 10MB per file, 5 backups)
    and console output.
    
    A log directory named by today's date (YYYY-MM-DD) is created (if it doesn't exist),
    and the log file name is <prompt_version>_<model_key>.log.
    """
    date_str = datetime.now().strftime("%Y-%m-%d")
    log_dir = os.path.join(base_dir, date_str)
    os.makedirs(log_dir, exist_ok=True)

    log_file = os.path.join(log_dir, f"{prompt_version}_{model_key}.log")
    log_formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s')

    file_handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=10 * 1024 * 1024, backupCount=5
    )
    file_handler.setFormatter(log_formatter)
    file_handler.setLevel(logging.INFO)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_formatter)
    console_handler.setLevel(logging.INFO)

    logger = logging.getLogger()  # root logger
    logger.setLevel(logging.INFO)

    # Clear existing handlers to avoid duplicates if called multiple times
    if logger.hasHandlers():
        logger.handlers.clear()

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


def load_filtered_json(json_path: str, csv_path: str) -> dict:
    """
    Lädt ein JSON-File und ein CSV-File, filtert das JSON basierend auf IDs
    aus dem Test-Set im CSV, und gibt die ersten zwei Einträge zurück.

    Args:
        json_path (str): Pfad zur JSON-Datei.
        csv_path (str): Pfad zur bereinigten CSV-Datei.

    Returns:
        dict: Gefiltertes Dictionary
    """
    # JSON laden
    with open(json_path, "r", encoding="utf-8") as json_file:
        all_json = json.load(json_file)

    # CSV laden und "test"-Einträge filtern
    df = pd.read_csv(csv_path)
    df_test = df[df["split_1000"] == "test"]
    test_ids = df_test["surrogate_id"].astype(str).tolist()

    # JSON nach diesen IDs filtern
    filtered_json = {
        key: value for key, value in all_json.items() if key in test_ids
    }

    # Nur die ersten zwei Einträge zurückgeben
    # filtered_json = dict(list(filtered_json.items())[:1])

    return all_json, filtered_json


def save_responses_csv(row_data: dict, filename: str) -> None:
    """
    Erstellt (falls noch nicht vorhanden) die Verzeichnisstruktur base_dir/model_name/ und speichert
    den kombinierten response-Datensatz in der CSV-Datei 'responses_{prompt_version}.csv'. Existiert die Datei,
    wird der Datensatz angehängt.
    
    Parameters:
    - row_data: dict
        Ein Dictionary, das die keys "surrogate_id", "response_a", "response_ab" und "response_abc" enthält.
    - base_dir: str
        Basisverzeichnis, unter dem der Unterordner für das Modell erstellt wird.
    - model_name: str
        Name des Modells, welcher als Unterordner genutzt wird.
    - prompt_version: str
        Versionsbezeichnung des Prompts (wird im Dateinamen integriert).
    """
    
    # Prüfen, ob die CSV-Datei bereits existiert
    if os.path.exists(filename):
        # Vorhandene Daten laden
        existing_df = pd.read_csv(filename, encoding="utf-8")
        new_df = pd.DataFrame([row_data])
        final_df = pd.concat([existing_df, new_df], ignore_index=True)
    else:
        # Neues DataFrame aus row_data erstellen
        final_df = pd.DataFrame([row_data])
    
    # Abspeichern der CSV-Datei
    final_df.to_csv(filename, index=False, encoding="utf-8")
    print(f"Ergebnisse gespeichert in {filename}")


def filter_existing_data(data_dict: dict, filename: str) -> dict:
    """
    Prüft, ob bereits ein CSV-File mit gespeicherten Antworten existiert und entfernt
    aus data_dict alle Einträge, deren surrogate_id bereits im File vorhanden sind.
    """

    if os.path.exists(filename):
        df_existing = pd.read_csv(filename, encoding="utf-8")

        # In der CSV als surrogate_id gespeicherte Ids abrufen
        existing_ids = set(df_existing["surrogate_id"].astype(str).values)
        # data_dict filtern, indem nur Einträge übrig bleiben, deren Key nicht in existing_ids enthalten ist
        filtered_data_dict = {sid: wohnung for sid, wohnung in data_dict.items() if str(sid) not in existing_ids}
        print(f"Gefiltert: {len(data_dict) - len(filtered_data_dict)} surrogates wurden entfernt.")
        return filtered_data_dict
    
    else:
        # Falls das File nicht existiert, werden keine Daten entfernt
        print("Keine vorhandene CSV-Datei gefunden, daher wird kein Eintrag entfernt.")
        return data_dict


def load_fewshot_wohnungen(version: str, all_json: dict, surrogate_id: int | str, fewshot_paths: dict, few_shot_length: int) -> list[dict]:
    """
    Liefert die Wohnungs‑Dicts der Few‑Shot‑Beispiele zur Zielwohnung.

    Parameters
    ----------
    version       : 'random' | 'distanz' | 'embedding'
    all_json      : ungefilterter Datensatz {surrogate_id: wohnung_dict}
    surrogate_id  : ID der Zielwohnung
    fewshot_paths : dict mit Dateipfaden: {'random': '…/random_fewshots.json', …}
    """
    # 1) richtige Few‑Shot‑Datei bestimmen
    path = fewshot_paths[version]
    fewshot_map = _load_json(path)

    # 2) Schlüssel an das JSON‑Format ("14690.0") anpassen
    key = str(float(surrogate_id))

    # 3) Wohnungs‑Dicts einsammeln
    wohnungen = []
    for fs_id in fewshot_map[key][:few_shot_length]:
        fs_key = str(int(fs_id)) 
        wohnung = all_json.get(fs_key)
        if wohnung is None:
            print(f"Few‑Shot‑ID {fs_id} fehlt im Datensatz – übersprungen.")
            continue
        wohnungen.append(wohnung)

    return wohnungen


@lru_cache(maxsize=None)
def _load_json(path: str | Path) -> dict:
    """Liest eine JSON‑Datei genau einmal pro Lauf ein."""
    with Path(path).open(encoding="utf-8") as f:
        return json.load(f)
    

def format_final_prompt(
    fewshot_prompts: list[str],
    anchor_prompt: str,
    section_titles: dict[str, str],
    separator: str = "\n---\n") -> str:
    """

    Args:
        fewshot_prompts: Liste von Prompt-Fragmenten (Strings).
        anchor_prompt: Der zentrale Prompt-Teil, auf den geschätzt wird.
        section_titles: Mapping für Section-Titel aus config.yaml, z.B.:
            {
                "intro": "Zu schätzende Wohnung:",
                "fewshot_hint": "Orientier dich bei deiner Schätzung an diesen Few‑Shot‑Beispielen:"
            }
        separator: Trenner zwischen den Sections (default "\n---\n").

    Returns:
        Der zusammengefügte Prompt-String.
    """
    # Few‑Shot‑Prompts formatieren
    formatted_fewshots = [
        f"Beispiel {i+1}:\n{p}"
        for i, p in enumerate(fewshot_prompts)
    ]

    # Sections sammeln, nutzt ausschließlich section_titles
    sections = [
        section_titles["intro"],
        anchor_prompt,
        section_titles["fewshot_hint"],
        *formatted_fewshots
    ]

    # Zusammenfügen
    return separator.join(sections)


def build_experiment_path(
    base_dir: str,
    model_name: str,
    active_prompt_version: str,
    abc_variante: str,
    few_shot_variation: str = None,
    few_shot_length: int = None,
    extension: str = "csv",) -> str:
    """
    Baut aus Deinen Config‑Parametern den Dateipfad zusammen.
    
    - base_dir: Hauptordner (z.B. output_response_path)
    - model_name: z.B. "gpt-4-mini" oder "o3-mini"
    - active_prompt_version: "abc_variationen" oder "fewshot_variationen"
    - abc_variante: z.B. "A", "B", "C"
    - few_shot_variation: ersetzt prompt_version im Dateinamen, wenn gesetzt
    - few_shot_length: Zahl, wird am Ende mit _<Zahl> angehängt
    - extension: "json", "csv" o.ä.
    """
    # 1) Nur einen Unterordner pro Model
    folder = os.path.join(base_dir, model_name)
    os.makedirs(folder, exist_ok=True)

    # 2) Filename je nach aktiver Variante
    if active_prompt_version == "few_shots_variationen":
        # prefix ist entweder die konkrete few_shot_variation oder – falls None/leer –
        # der String "fewshot_variationen"
        prefix = few_shot_variation if few_shot_variation else active_prompt_version
        filename = f"{prefix}_{abc_variante}"
        if few_shot_length is not None:
            filename = f"{filename}_{few_shot_length}"
    else:
        # reine abc-Variante
        filename = active_prompt_version

    # 3) Endung dranhängen und Pfad zurückgeben
    return os.path.join(folder, f"{filename}.{extension}")


if __name__ == "__main__":
    # YAML-Konfigurationsdatei laden
    with open("skripte/llm/config.yaml", "r") as file:
        config = yaml.safe_load(file)
    
    pfad_abc_json = config["prompts"]["abc_json"]

    # JSON-Datei laden
    with open(pfad_abc_json, "r", encoding="utf-8") as json_file:
        wohnungen_json = json.load(json_file)
    
    # Da wohnungen_json ein Dictionary ist, werden die Werte in eine Liste umgewandelt,
    # damit man per Index auf einzelne Einträge zugreifen kann.
    wohnungen_list = list(wohnungen_json.values())
    
    # Beispiel: ersten Eintrag verwenden
    if wohnungen_list:
        wohnung = wohnungen_list[0]
        # Prompt mit Mietpreis-Feldern (include_mietpreis=True)
        prompt_text_include = build_prompt(wohnung, "abc", include_mietpreis=True)
        print("Prompt (Mietpreis enthalten):")
        print(prompt_text_include)
        
        # Prompt ohne Mietpreis-Felder (include_mietpreis=False)
        prompt_text_exclude = build_prompt(wohnung, "abc", include_mietpreis=False)
        print("Prompt (Mietpreis entfernt):")
        print(prompt_text_exclude)
    else:
        print("Keine Wohnungsdaten gefunden.")
