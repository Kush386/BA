import yaml
import time
import pandas as pd
import re

from openai_utils import (
    build_prompt, 
    call_openai, 
    configure_logging, 
    save_responses_csv, 
    load_filtered_json, 
    filter_existing_data, 
    get_client,
    build_experiment_path,
    load_all_class_representatives,
    get_base_class,
    get_classes_ids_for_context,
    format_final_prompt_lampo)


def run_prompting(
    client,
    logger,
    instruction: str,
    model_conf: dict,
    model_key: str,
    prompt_versions: list,
    abc_variante: str,
    json_path: str,
    csv_path: str,
    filename: str,
    lampo_base_path: str,
    repr_df: pd.DataFrame,
    method: str) -> pd.DataFrame:

    """
    Runs the prompting process for each entry in `data_dict`, constructing the prompt and calling the OpenAI model. 
    Returns a DataFrame with two columns: 'key' and <model_key>_<prompt_version>.
    """
    
    start_time = time.time()
    logger.info(f"Prompting mit LLM: {model_key}")

    # regression base results einlesen
    lampo_base_df = pd.read_csv(lampo_base_path)

    # Daten einlesen fürs prompting
    all_json, test_json = load_filtered_json(json_path=json_path, csv_path=csv_path)
    price_map = pd.read_csv(csv_path, usecols=['surrogate_id', 'preis'], dtype={'surrogate_id': str}).set_index('surrogate_id')['preis'].to_dict()


    # Entfernt alle bereits geprompteten Surro-IDs
    test_json = filter_existing_data(data_dict=test_json, filename=filename)
    # Klassenrepresentation
    if method == "lampo":
        class_repr = load_all_class_representatives(repr_df, all_json, price_map, add_price=False)
    else: 
        class_repr = load_all_class_representatives(repr_df, all_json, price_map, add_price=True)
    
    # loop über alle Testdaten
    total_items = len(test_json)
    for idx, (surrogate_id, wohnung_anchor) in enumerate(test_json.items(), start=1):
        logger.info(f"[{idx}/{total_items}] Verarbeite Wohnung {surrogate_id} ...")
        
        responses_combined = {"surrogate_id": surrogate_id}

        for version in prompt_versions:

            base_cls = get_base_class(lampo_base_df, surrogate_id)
            classes_ids = get_classes_ids_for_context(base_cls, repr_df, window=4)
            wohnung_a = build_prompt(wohnung_anchor, abc_variante)

            for class_id in classes_ids:
                vergleichswohnung = class_repr[class_id]
                wohnung_b = build_prompt(vergleichswohnung, abc_variante)

                final_prompt = format_final_prompt_lampo(wohnung_a=wohnung_a, wohnung_b=wohnung_b, instruction=instruction)

                # promptet
                response = get_rent_estimate(
                    client=client,
                    prompt=final_prompt,
                    model_conf=model_conf,
                    model_key=model_key
                )

                logger.info(f"Antwort [{response}]")

                # Speichern der responses
                responses_combined["base_class"] = base_cls
                responses_combined["class_id"] = class_id
                responses_combined["response"] = response

                # speichert immer alle Zeilen gleichzeitig
                save_responses_csv(
                    row_data=responses_combined, 
                    filename=filename)
                
            else:
                raise ValueError(f"Falsche Methode gewählt: '{method}' ist nicht gültig. Erlaubt sind 'klassfikation' und 'lampo'.")
            
        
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
        
        """""
        # Falls response eine Liste ist (n > 1)
        if isinstance(response, list):
            if all(re.fullmatch(r"\d+", r) for r in response):
                return [int(r) for r in response]

            else:
                print("Versuch:", attempt)
        """
    return response


def main():
    # -------------------------------------------
    # config File einlesen und Variabeln zuweisen
    # -------------------------------------------
    with open("skripte/modelle/llm/config.yaml", "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    # Prompt Anleitung & Modelkonfigurationen
    models_config = config["models"] 
    instruction = config["prompt_templates_lampo"]["instruction"]
    # Variationen
    active_prompt_version = config["active_variation"]
    prompt_versions = config["prompt_variationen"][active_prompt_version]
    abc_variante = config["abc_variante"]
    few_shot_variation = config["few_shot_variation"]
    few_shot_length = config["few_shot_length"] 
    method = config["method"]
    # Pfade
    path_abc_json = config["prompts"]["abc_json"]
    lampo_base_path = config["prompts"]["lampo"]["base_results"]
    env_path = config["env"]
    path_bereinigt = config["data"]["bereinigt"]
    output_response_path = config["output"]["response_path"]
    output_logging_path = config["output"]["logging_path"]
    path_repr = config["prompts"]["lampo"]["class_repr"]

    # Daten einlesen
    repr_df = pd.read_csv(path_repr)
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
            abc_variante=abc_variante,
            method=method,
            few_shot_variation=few_shot_variation,
            few_shot_length=few_shot_length
        )
        
        # Run prompting
        run_prompting(
            client=client,
            logger=logger,
            instruction= instruction,
            model_conf=model_conf,
            model_key=model_key,
            prompt_versions=prompt_versions,
            abc_variante=abc_variante,
            json_path=path_abc_json,
            csv_path=path_bereinigt,
            filename=filename,
            lampo_base_path=lampo_base_path,
            repr_df=repr_df,
            method=method
        )
    
if __name__ == "__main__":
    main()
