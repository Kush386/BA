import os
import yaml
import time
import pandas as pd
import re
from dotenv import load_dotenv
from openai import OpenAI 

from skripte.llm.prompts.prompt_manager import build_prompt, call_openai, configure_logging, save_responses_csv, load_filtered_json, filter_existing_data


def run_prompting(
    client: OpenAI,
    logger,
    instruction_text: str,
    data_dict: dict,
    model_conf: dict,
    model_key: str,
    prompt_versions: list,
    output_response_path: str) -> pd.DataFrame:

    """
    Runs the prompting process for each entry in `data_dict`, constructing the prompt and calling the OpenAI model. 
    Returns a DataFrame with two columns: 'key' and <model_key>_<prompt_version>.
    """
    start_time = time.time()
    logger.info(f"Prompting mit LLM: {model_key}")

    # Entfernt alle bereits geprompteten Surro-IDs
    data_dict = filter_existing_data(
        data_dict=data_dict, 
        base_dir=output_response_path,
        model_name=model_key,
        prompt_key="abc_variationen"
        )
    
    total_items = len(data_dict)
    for idx, (surrogate_id, wohnung) in enumerate(data_dict.items(), start=1):
        logger.info(f"[{idx}/{total_items}] Verarbeite Wohnung {surrogate_id} ...")
        
        responses_combined = {"surrogate_id": surrogate_id}

        for version in prompt_versions:
            details_prompt = build_prompt(wohnung, version, include_mietpreis=False)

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
            prompt_version="abc_variationen")
            
    end_time = time.time()
    logger.info(f"=== Skript beendet. Laufzeit: {end_time - start_time:.2f} Sekunden ===")
    return 


def abc_prompting(
        client: OpenAI,
        models_config: dict, 
        prompt_versions: list, 
        instruction_text: str, 
        filtered_json: dict, 
        output_logging_path: str,
        output_response_path: str):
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
            data_dict=filtered_json,
            model_conf=model_conf,
            model_key=model_key,
            prompt_versions=prompt_versions,
            output_response_path=output_response_path,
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
    prompt_versions = config["abc_variationen"]
    models_config = config["models"]  
    # Pfade
    path_abc_json = config["prompts"]["abc_json"]
    env_path = config["env"]
    path_bereinigt = config["data"]["bereinigt"]
    output_response_path = config["output"]["response_path"]
    output_logging_path = config["output"]["logging_path"]

    # Client configurieren
    load_dotenv(env_path)
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    # Daten einlesen fürs prompting
    filtered_json = load_filtered_json(json_path=path_abc_json, csv_path=path_bereinigt)

    abc_prompting(
        client=client,
        models_config=models_config,
        prompt_versions=prompt_versions,
        instruction_text=instruction_text,
        filtered_json=filtered_json,
        output_logging_path=output_logging_path,
        output_response_path=output_response_path
    )


if __name__ == "__main__":
    main()
