import json
import yaml
import pandas as pd
import os
import ast
import re
import math
import logging
import logging.handlers
from copy import deepcopy
from openai import OpenAI
from dotenv import load_dotenv
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import List, Any, Dict


# ========================================================================================================
# Setup & Daten ------------------------------------------------------------------------------------------
# ========================================================================================================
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


def load_filtered_json(json_path: str, csv_path: str, split: str) -> dict:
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
    df_test = df[df[split] == "test"]
    test_ids = df_test["surrogate_id"].astype(str).tolist()

    # JSON nach diesen IDs filtern
    filtered_json = {
        key: value for key, value in all_json.items() if key in test_ids
    }

    # Subset selektieren
    # filtered_json = dict(list(filtered_json.items())[:1000])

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
    

@lru_cache(maxsize=None)
def _load_json(path: str | Path) -> dict:
    """Liest eine JSON‑Datei genau einmal pro Lauf ein."""
    with Path(path).open(encoding="utf-8") as f:
        return json.load(f)


def load_price_map(csv_path: str) -> dict:
    # IDs und Preise als int bzw. float lesen
    return (
        pd.read_csv(csv_path, usecols=['surrogate_id', 'preis'], dtype={'surrogate_id': int})
          .set_index('surrogate_id')['preis']
          .to_dict()
    ) 


def build_experiment_path(
    base_dir: str,
    model_name: str,
    active_prompt_version: str,
    abc_variante: str,
    method: str,
    split: str,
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

    filename = f"{filename}_{method}_{split}"

    # 3) Endung dranhängen und Pfad zurückgeben
    return os.path.join(folder, f"{filename}.{extension}")


# ========================================================================================================
# OPENAI -------------------------------------------------------------------------------------------------
# ========================================================================================================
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


def call_openai(client, prompt: dict, model_conf: dict, model_key: str) -> str:
    """
    Führt den Aufruf an das entsprechende LLM durch und gibt die Antwort zurück.
    """

    params = {k: v for k, v in model_conf.items() if k != 'messages'}
    
    messages = [{
        'role': 'user',
        'content': prompt  
    }]
    
    completion = client.chat.completions.create(
        model = model_key,
        **params,
        messages=messages,
    )

    # Rail: return [choice.message.content for choice in completion.choices]
    # Normal: return completion.choices[0].message.content.strip()
    return [choice.message.content for choice in completion.choices]


# ========================================================================================================
# Prompt -------------------------------------------------------------------------------------------------
# ========================================================================================================
def build_prompt(wohnung: dict, scope: str) -> str:
    """
    Baut einen formatierten Prompt-String mit flacher Struktur aus ausgewählten Merkmalen einer Wohnung.

    Parameters
    ----------
    wohnung : dict
        Ein Dictionary, das einen Wohnungsdatensatz enthält.
    scope : str
        Gibt an, welche Sektionen ins Prompt übernommen werden:
        'a'   = nur Wohnungsmerkmale
        'ab'  = Wohnungs- und Gemeindemerkmale
        'abc' = alle drei Merkmalsgruppen
    """

    scope_map = {
        "a":   ["Wohnungsmerkmale"],
        "ab":  ["Wohnungsmerkmale", "Gemeindemerkmale"],
        "abc": ["Wohnungsmerkmale", "Gemeindemerkmale", "Individuelle_Umgebungsmerkmale"],
    }

    # Flache Zusammenführung aller relevanten Teilbereiche
    merged = {}
    for section in scope_map[scope]:
        merged.update(wohnung.get(section, {}))

    # Formatierung ohne Hochkommas um Keys
    lines = [f"{key}: {value}" for key, value in merged.items()]
    return "\n".join(lines)


def format_final_prompt(
    instruction_text: str,
    fewshot_prompts: list[str],
    anchor_prompt: str):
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
    blocks = []
    blocks.append(instruction_text)
    blocks.append("Zu schätzende Wohnung:")
    blocks.append("{\n" + anchor_prompt + "\n}")

    blocks.append("Orientier dich bei deiner Schätzung an den folgenden Beispielen:")
    # Few‑Shot‑Prompts formatieren
    formatted_fewshots = [
        f"Beispiel {i+1}:\n{{\n{p}\n}}"
        for i, p in enumerate(fewshot_prompts)
    ]

    blocks.extend(formatted_fewshots)

    return "\n\n".join(blocks)


def load_fewshot_wohnungen(
        version: str, 
        all_json: dict, 
        surrogate_id: int | str, 
        fewshot_paths: dict, 
        few_shot_length: int,
        price_map: dict) -> list[dict]:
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

    # 2) Schlüssel 
    key = str(surrogate_id)

    # 3) Wohnungs‑Dicts einsammeln
    wohnungen = []
    for fs_id in fewshot_map[key][:few_shot_length]:
        fs_key = str(int(fs_id)) 

         # Original unangetastet lassen
        src = all_json.get(fs_key)
        w = deepcopy(src)                     

        # ---- Mietpreis anhängen ------------------------------------------
        preis = price_map.get(fs_key)
        wm_alt = w.get("Wohnungsmerkmale", {})
        w["Wohnungsmerkmale"] = {"Mietpreis CHF": preis, **wm_alt}

        # ---- speichern -------------------------------
        wohnungen.append(w)

    return wohnungen


# ========================================================================================================
# LAMPO --------------------------------------------------------------------------------------------------
# ========================================================================================================
def load_all_class_representatives(
        repr_df: pd.DataFrame,
        all_json: dict,
        price_map: dict,
        add_price: bool = True
) -> dict:
    """
    Gibt ein Dict {klasse: wohnung_dict} aller Repräsentanten zurück.
    Wenn add_price=True, wird der Preis aus price_map im gleichen Stil wie in load_fewshot_wohnungen ergänzt.
    """
    class_repr = {}

    for _, row in repr_df.iterrows():
        cls = int(row["price_class"])
        fs_key = str(int(row["surrogate_id"]))

        src = all_json.get(fs_key)
        if not src:
            continue

        w = deepcopy(src)

        if add_price:
            preis = price_map.get(fs_key)
            wm_alt = w.get("Wohnungsmerkmale", {})
            w["Wohnungsmerkmale"] = {"Mietpreis CHF": preis, **wm_alt}

        class_repr[cls] = w

    return class_repr


def get_base_class(base_results_df: pd.DataFrame, surrogate_id: Any) -> int:
    """
    Berechnet für eine gegebene surrogate_id:
      1) Parsen der Spalte 'response_embedding'
      2) Mittelwertbildung der numerischen Werte
      3) Zuordnung in Klassen 1–31, wobei
         Klasse k  <=>  (k*250) < Preis ≤ ((k+1)*250)

    Args:
        base_results_df: DataFrame mit Spalten ['surrogate_id','response_embedding']
        surrogate_id:   Zu suchender Key

    Returns:
        int: Klasse in [1 … 31]
    """
    row = base_results_df.loc[base_results_df['surrogate_id'].astype(str).str.strip() == str(surrogate_id).strip()]
    
    if row.empty:
        raise ValueError(f"surrogate_id {surrogate_id} nicht gefunden.")
    
    values = ast.literal_eval(row.iloc[0]['response_embedding'])
    mean_price = sum(map(float, values)) / len(values)

    # Fix: -1, damit 1950 -> ceil(1950/250)=8 → 8-1 = 7
    cls = math.ceil(mean_price / 250) - 1
    cls = max(1, min(cls, 31))
    return cls


def get_classes_ids_for_context(
    base_class: int,
    class_repr_df: pd.DataFrame,
    window: int = 4
) -> List[Any]:
    """
    Wählt aus dem class_repr_df für eine Base-Klasse bis zu `window` Nachbarn unterhalb
    und oberhalb sowie die Base-Klasse selbst aus (insgesamt bis zu 2*window+1 IDs).

    Args:
        base_class:     Integer zwischen 1 und max(class_repr_df['class'])
        class_repr_df:  DataFrame mit Spalten ['surrogate_id','class']
        window:         Anzahl der Nachbarn unter/oberhalb (Standard 4)

    Returns:
        List[Any]: Liste der ausgewählten surrogate_ids, sortiert nach Klasse aufsteigend
    """
    # Sicherstellen, dass base_class in den Grenzen liegt
    # Grenzen bestimmen, damit wir nicht unter Klasse 1 oder über die max-Klasse hinausgehen

    min_class = class_repr_df['price_class'].min()
    max_class = class_repr_df['price_class'].max()
    lower = max(min_class, base_class - window)
    upper = min(max_class, base_class + window)

    # Nur Klassen im gültigen Intervall, inklusive der Base-Klasse selbst
    df = class_repr_df[class_repr_df['price_class'].between(lower, upper)].copy()

    # Abstand zur Base-Klasse berechnen und sortieren
    df['dist'] = (df['price_class'] - base_class).abs()
    df = df.sort_values(['dist', 'price_class']).head(2*window + 1)

    # Endgültig nach Klasse aufsteigend ausgeben
    df = df.sort_values('price_class')
    return df['price_class'].tolist()


def format_final_prompt_lampo(
        wohnung_a: List[dict],
        wohnung_b: List[dict],
        instruction: str) -> str:
    """
    Zeigt die Klasse mit lokaler ID, listet alle Interval-Beschreibungen auf,
    gibt eine Orientierung an den Few-Shot-Beispielen und zeigt diese Beispiele.
    """
    blocks = []
    
    # base prompt
    blocks.append(instruction)

    """
    # Anchor Prompt
    blocks.append("Wohnung A:\n{\n" + wohnung_a + "\n}")
    blocks.append("Wohnung B:\n{\n" + wohnung_b + "\n}")
    """

    # swaped 
    blocks.append("Wohnung A:\n{\n" + wohnung_b + "\n}")
    blocks.append("Wohnung B:\n{\n" + wohnung_a + "\n}")

    return "\n\n".join(blocks)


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
