import os
import yaml
import time
import pandas as pd
import re
from dotenv import load_dotenv
from openai import OpenAI 

from skripte.llm.prompts.prompt_manager import (
    build_prompt, 
    call_openai, 
    configure_logging, 
    save_responses_csv, 
    load_filtered_json, 
    filter_existing_data, 
    load_fewshot_wohnungen)


def run_prompting(
    client: OpenAI,
    logger,
    instruction_text: str,
    model_conf: dict,
    model_key: str,
    prompt_versions: list,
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
    
    total_items = len(filtered_json)
    for idx, (surrogate_id, wohnung_anchor) in enumerate(filtered_json.items(), start=1):
        logger.info(f"[{idx}/{total_items}] Verarbeite Wohnung {surrogate_id} ...")
        
        responses_combined = {"surrogate_id": surrogate_id}

        for version in prompt_versions:
            if active_prompt_version == "few_shots_variationen":   
                  
                fs_wohnungen = load_fewshot_wohnungen(version, all_json, surrogate_id, few_shot_path, few_shot_length)

                # Jetzt erst Prompts bauen
                fewshot_prompts = [build_prompt(fs_wohnung, "abc", include_mietpreis=True) for fs_wohnung in fs_wohnungen]
                anchor_prompt = build_prompt(wohnung_anchor, "abc", include_mietpreis=False)

                formatted_fewshots = [
                    f"Beispiel {i+1}:\n{p}\n"
                    for i, p in enumerate(fewshot_prompts)
                ]

                details_prompt = (
                    anchor_prompt
                    + "\nOrientier dich bei deiner Schätzung an diese Few‑Shot‑Beispiele:\n"
                    + "---\n".join(formatted_fewshots)
                )

            else:
                details_prompt = build_prompt(
                    wohnung_anchor, version, include_mietpreis=False
                )

            response = get_rent_estimate(
                client=client,
                instruction=instruction_text,
                prompt=details_prompt,
                model_conf=model_conf,
                model_key=model_key
            )
            
            logger.info(f"[{idx}] Antwort: {response}")

            # Speichern der responses
            responses_combined[f"response_{version}"] = response

        save_responses_csv(
            row_data=responses_combined, 
            base_dir=output_response_path, 
            model_name=model_key, 
            prompt_version=active_prompt_version)

            
    end_time = time.time()
    logger.info(f"=== Skript beendet. Laufzeit: {end_time - start_time:.2f} Sekunden ===")
    return 


def start_prompting(
        client: OpenAI,
        models_config: dict, 
        prompt_versions: list, 
        instruction_text: str, 
        json_path: str,
        csv_path: str,
        few_shot_path: str,
        few_shot_length: int,
        output_logging_path: str,
        output_response_path: str,
        active_prompt_version: str):
    """
    Encapsulates the loop over all models and prompt versions, returning a list of DataFrames (one per model/prompt_version combination).
    """
    
    for model_key, model_conf in models_config.items():

        # Configure logging for each (model_key, version) run
        logger = configure_logging(
            base_dir=output_logging_path, 
            prompt_version="abc_variationen", 
            model_key=model_key)

        # Run prompting
        run_prompting(
            client=client,
            logger=logger,
            instruction_text=instruction_text,
            model_conf=model_conf,
            model_key=model_key,
            prompt_versions=prompt_versions,
            json_path=json_path,
            csv_path=csv_path,
            few_shot_path=few_shot_path,
            few_shot_length=few_shot_length,
            output_response_path=output_response_path,
            active_prompt_version=active_prompt_version
        )

    return


def get_rent_estimate(client, instruction: str, prompt: dict, model_conf: dict, model_key: str, max_retries: int = 3) -> int:
    """
    Ruft call_openai auf und gibt nur dann eine Ganzzahl zurück, 
    wenn die Antwort tatsächlich ausschließlich aus Ziffern besteht.
    Wiederholt den Aufruf (max. max_retries mal), falls das nicht der Fall ist.
    """
    for attempt in range(max_retries):
        response = call_openai(
            client=client,
            instruction=instruction,
            prompt=prompt,
            model_conf=model_conf,
            model_key=model_key
        )

        # Prüfen, ob Antwort eine reine Ganzzahl ist (z.B. "2500")
        if re.fullmatch(r"\d+", response):
            
            return int(response)

    return response


def main():
    # 1. Load overall config
    with open("skripte/llm/config.yaml", "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    # 2. Extract config fields
    # Prompt Anleitung und Version und Modelkonfiguration
    instruction_text = config["prompt_templates"]["instruction"]
    active_prompt_version = config["active_variation"]
    few_shot_length = config["few_shot_length"]
    prompt_versions = config["prompt_variationen"][active_prompt_version]
    models_config = config["models"]  
    # Pfade
    path_abc_json = config["prompts"]["abc_json"]
    few_shot_path = config["prompts"]["few_shots"]
    env_path = config["env"]
    path_bereinigt = config["data"]["bereinigt"]
    output_response_path = config["output"]["response_path"]
    output_logging_path = config["output"]["logging_path"]

    # Client configurieren
    load_dotenv(env_path)
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    
    start_prompting(
        client=client,
        models_config=models_config,
        prompt_versions=prompt_versions,
        instruction_text=instruction_text,
        json_path=path_abc_json,
        csv_path=path_bereinigt,
        few_shot_path=few_shot_path,
        few_shot_length=few_shot_length,
        output_logging_path=output_logging_path,
        output_response_path=output_response_path,
        active_prompt_version = active_prompt_version,
    )


if __name__ == "__main__":
    main()
