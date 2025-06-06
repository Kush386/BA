import yaml
import time
import pandas as pd

from openai_utils import (
    build_prompt, 
    call_openai,
    configure_logging, 
    save_responses_csv, 
    load_filtered_json, 
    filter_existing_data, 
    load_fewshot_wohnungen,
    format_final_prompt,
    get_client,
    build_experiment_path)


def run_prompting(
    client,
    logger,
    instruction_zero: str,
    instruction_few: str,
    model_conf: dict,
    model_key: str,
    prompt_versions: list,
    abc_variante: str,
    json_path: str,
    csv_path: str,
    few_shot_path: str,
    few_shot_length: int,
    active_prompt_version: str,
    filename: str,
    split: str) -> pd.DataFrame:

    """
    Runs the prompting process for each entry in `data_dict`, constructing the prompt and calling the OpenAI model. 
    Returns a DataFrame with two columns: 'key' and <model_key>_<prompt_version>.
    """
    
    start_time = time.time()
    logger.info(f"Prompting mit LLM: {model_key}")

    # Daten einlesen fürs prompting
    all_json, test_json = load_filtered_json(json_path=json_path, csv_path=csv_path, split=split)
    price_map = pd.read_csv(csv_path, usecols=['surrogate_id', 'preis'], dtype={'surrogate_id': str}).set_index('surrogate_id')['preis'].to_dict()

    # Entfernt alle bereits geprompteten Surro-IDs
    test_json = filter_existing_data(data_dict=test_json, filename=filename)
    
    # loop über alle Testdaten
    total_items = len(test_json)
    for idx, (surrogate_id, wohnung_anchor) in enumerate(test_json.items(), start=1):
        logger.info(f"[{idx}/{total_items}] Verarbeite Wohnung {surrogate_id} ...")
        
        responses_combined = {"surrogate_id": surrogate_id}

        for version in prompt_versions:

            if active_prompt_version == "few_shots_variationen":   
                # fewshots laden und prompt zusammenstellen
                fs_wohnungen = load_fewshot_wohnungen(version, all_json, surrogate_id, few_shot_path, few_shot_length, price_map)
                fewshot_prompts = [build_prompt(fs_wohnung, abc_variante) for fs_wohnung in fs_wohnungen]
                anchor_prompt = build_prompt(wohnung_anchor, abc_variante)
                final_prompt = format_final_prompt(instruction_text=instruction_few, fewshot_prompts=fewshot_prompts, anchor_prompt=anchor_prompt)

            else:
                # abc prompt ohne fewshots
                anchor_prompt= build_prompt(wohnung_anchor, version)
                # Finalen Prompt erstellen
                final_prompt = "\n\n".join([
                    instruction_zero.strip(),
                    "Zu schätzende Wohnung:",
                    "{",
                      anchor_prompt.strip(),
                    "}"  
                ])

            # promptet mit retry logik, falls llm mehr als eine Zahl zurück gibt
            response = get_rent_estimate(
                client=client,
                prompt=final_prompt,
                model_conf=model_conf,
                model_key=model_key
            )
            
            logger.info(f"[{idx}] Antwort: {response}")

            # Speichern der responses
            responses_combined[f"response_{version}"] = response

        # speichert immer alle Zeilen gleichzeitig
        save_responses_csv(
            row_data=responses_combined, 
            filename=filename)
     
    end_time = time.time()
    logger.info(f"=== Skript beendet. Laufzeit: {end_time - start_time:.2f} Sekunden ===")
    return 


def get_rent_estimate(
        client,
        prompt: dict, 
        model_conf: dict, 
        model_key: str, 
        max_retries: int = 1) -> int:
    """
    Ruft call_openai auf und gibt nur dann eine Ganzzahl zurück, 
    wenn die Antwort tatsächlich ausschließlich aus Ziffern besteht.
    Wiederholt den Aufruf (max. max_retries mal), falls das nicht der Fall ist.
    """
    for attempt in range(max_retries):

        response = call_openai(
            client=client,
            prompt=prompt,
            model_conf=model_conf,
            model_key=model_key
        )

        """"
        # Prüfen, ob Antwort eine reine Ganzzahl ist (z.B. "2500")
        if re.fullmatch(r"\d+", response):
            return int(response)
        """
    return response


def main():
    # -------------------------------------------
    # config File einlesen und Variabeln zuweisen
    # -------------------------------------------
    with open("skripte/modelle/llm/config.yaml", "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    # Prompt Anleitung & Modelkonfigurationen
    env_path = config["env"]
    models_config = config["models"]
    instruction_zero = config["prompt_templates"]["instruction_zero"]
    instruction_few = config["prompt_templates"]["instruction_few"]
    method = config["method"]
    split = config["split"]
    # Variationen
    active_prompt_version = config["active_variation"]
    prompt_versions = config["prompt_variationen"][active_prompt_version]
    abc_variante = config["abc_variante"]
    few_shot_variation = config["few_shot_variation"]
    few_shot_length = config["few_shot_length"] 
    # Pfade
    # path_abc_json = config["prompts"]["abc_json"]
    # few_shot_path = config["prompts"]["few_shots"]
    # path_bereinigt = config["data"]["bereinigt"]

    # Version mit mehr Daten
    path_abc_json = config["prompts"]["abc_json_20250529"]
    few_shot_path = config["prompts"]["few_shots_20250529"]
    path_bereinigt = config["data"]["bereinigt_20250529"]


    output_response_path = config["output"]["response_path"]
    output_logging_path = config["output"]["logging_path"]

    # -------------------------------------------
    # Client configurieren
    # -------------------------------------------
    client = get_client(env_path=env_path)

    # -------------------------------------------
    # Prompting Prozess starten
    # -------------------------------------------
    if active_prompt_version  == "few_shots_variationen":
        if few_shot_variation != 'alle':
            prompt_versions = [pv for pv in prompt_versions if pv == few_shot_variation]
        else:
            few_shot_variation= None
    elif active_prompt_version == "abc_variationen":
        if abc_variante != 'alle':
            prompt_versions = [pv for pv in prompt_versions if pv == abc_variante]
    

    for model_key, model_conf in models_config.items():
        # Configure logging for each (model_key, version) run
        logger = configure_logging(
            base_dir=output_logging_path, 
            prompt_version=active_prompt_version, 
            model_key=model_key
            )
        
        # Filenamen zusammenbasteln
        filename = build_experiment_path(
            base_dir=output_response_path,
            model_name=model_key,
            active_prompt_version=active_prompt_version,
            method= method,
            split=split,
            abc_variante=abc_variante,
            few_shot_variation=few_shot_variation,
            few_shot_length=few_shot_length
        )


        # Run prompting
        run_prompting(
            client=client,
            logger=logger,
            instruction_zero=instruction_zero,
            instruction_few=instruction_few,
            model_conf=model_conf,
            model_key=model_key,
            prompt_versions=prompt_versions,
            abc_variante=abc_variante,
            json_path=path_abc_json,
            csv_path=path_bereinigt,
            few_shot_path=few_shot_path,
            few_shot_length=few_shot_length,
            active_prompt_version=active_prompt_version,
            filename=filename,
            split=split
        )
    

if __name__ == "__main__":
    main()
