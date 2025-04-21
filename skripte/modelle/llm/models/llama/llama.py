import yaml
import time
import pandas as pd
import re

from llama_cpp import Llama   # Auskommentiert, weil die nur auf dem Server installiert library ist
from llama_utils import (build_prompt, 
    call_llama, 
    configure_logging, 
    save_responses_csv, 
    load_filtered_json, 
    filter_existing_data, 
    load_fewshot_wohnungen,
    format_final_prompt)


def run_prompting(
    client,
    logger,
    instruction_text: str,
    hinweis_text: str,
    model_key: str,
    prompt_versions: list,
    abc_variante: str,
    json_path: str,
    csv_path: str,
    few_shot_path: str,
    few_shot_length: int,
    output_response_path: str,
    active_prompt_version: str) -> pd.DataFrame:

    """
    Runs the prompting process for each entry in `data_dict`, constructing the prompt and calling the OpenAI model. 
    Returns a DataFrame with two columns: 'key' and <model_key>_<prompt_version>.
    """
    
    start_time = time.time()
    logger.info(f"Prompting mit LLM: {model_key}")

    # Daten einlesen fürs prompting
    all_json, filtered_json = load_filtered_json(json_path=json_path, csv_path=csv_path)

    # Entfernt alle bereits geprompteten Surro-IDs
    filtered_json = filter_existing_data(
        data_dict=filtered_json, 
        base_dir=output_response_path,
        model_name=model_key,
        prompt_key=active_prompt_version
        )
    
    # loop über alle Testdaten
    total_items = len(filtered_json)
    for idx, (surrogate_id, wohnung_anchor) in enumerate(filtered_json.items(), start=1):
        logger.info(f"[{idx}/{total_items}] Verarbeite Wohnung {surrogate_id} ...")
        
        responses_combined = {"surrogate_id": surrogate_id}

        for version in prompt_versions:

            if active_prompt_version == "few_shots_variationen":   
                # fewshots laden und prompt zusammenstellen
                fs_wohnungen = load_fewshot_wohnungen(version, all_json, surrogate_id, few_shot_path, few_shot_length)
                fewshot_prompts = [build_prompt(fs_wohnung, abc_variante, include_mietpreis=True) for fs_wohnung in fs_wohnungen]
                anchor_prompt = build_prompt(wohnung_anchor, abc_variante, include_mietpreis=False)
                final_prompt = format_final_prompt(fewshot_prompts, anchor_prompt, hinweis_text)

            else:
                # abc prompt ohne fewshots
                final_prompt = build_prompt(wohnung_anchor, version, include_mietpreis=False)

            # promptet mit retry logik, falls llm mehr als eine Zahl zurück gibt
            response = get_rent_estimate(
                client=client,
                instruction=instruction_text,
                prompt=final_prompt
            )
            
            logger.info(f"[{idx}] Antwort: {response}")

            # Speichern der responses
            responses_combined[f"response_{version}"] = response

        # speichert immer alle Zeilen gleichzeitig
        save_responses_csv(
            row_data=responses_combined, 
            base_dir=output_response_path, 
            model_name=model_key, 
            prompt_version=active_prompt_version)

            
    end_time = time.time()
    logger.info(f"=== Skript beendet. Laufzeit: {end_time - start_time:.2f} Sekunden ===")
    return 


def get_rent_estimate(
        client,
        instruction: str, 
        prompt: dict, 
        max_retries: int = 3) -> int:
    """
    Ruft call_openai auf und gibt nur dann eine Ganzzahl zurück, 
    wenn die Antwort tatsächlich ausschließlich aus Ziffern besteht.
    Wiederholt den Aufruf (max. max_retries mal), falls das nicht der Fall ist.
    """
    for attempt in range(max_retries):
        response = call_llama(
            client=client,
            instruction=instruction,
            prompt=prompt
        )

        # Prüfen, ob Antwort eine reine Ganzzahl ist (z.B. "2500")
        if re.fullmatch(r"\d+", response):
            
            return int(response)

    return response


def main():
    # -------------------------------------------
    # config File einlesen und Variabeln zuweisen
    # -------------------------------------------
    with open("skripte/llm/config.yaml", "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    # Prompt Anleitung & Modelkonfigurationen
    model = config["model"] 
    instruction_text = config["prompt_templates"]["instruction"]
    hinweis_text = config["prompt_templates"]["hinweise"]
    # Variationen
    active_prompt_version = config["active_variation"]
    prompt_versions = config["prompt_variationen"][active_prompt_version]
    abc_variante = config["abc_variante"]
    few_shot_length = config["few_shot_length"] 
    # Pfade
    llama_model_path = config["llama_model_path"]
    path_abc_json = config["prompts"]["abc_json"]
    few_shot_path = config["prompts"]["few_shots"]
    path_bereinigt = config["data"]["bereinigt"]
    output_response_path = config["output"]["response_path"]
    output_logging_path = config["output"]["logging_path"]

    # -------------------------------------------
    # Client configurieren
    # -------------------------------------------
    model_path = llama_model_path                              
    client = Llama(model_path=model_path, n_gpu_layers=-1, verbose=False) 

    # -------------------------------------------
    # Prompting Prozess starten
    # -------------------------------------------

    # Configure logging for each (model_key, version) run
    model_key, model_conf = next(iter(model.items()))
    
    logger = configure_logging(
        base_dir=output_logging_path, 
        prompt_version=active_prompt_version, 
        model_key=model_key)
    
    # Run prompting
    run_prompting(
        client=client,
        logger=logger,
        instruction_text=instruction_text,
        hinweis_text=hinweis_text,
        model_key=model_key,
        prompt_versions=prompt_versions,
        abc_variante=abc_variante,
        json_path=path_abc_json,
        csv_path=path_bereinigt,
        few_shot_path=few_shot_path,
        few_shot_length=few_shot_length,
        output_response_path=output_response_path,
        active_prompt_version=active_prompt_version
    )
    

if __name__ == "__main__":
    main()
