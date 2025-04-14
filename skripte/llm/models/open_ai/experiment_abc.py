import os
import yaml
import time
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI 

from skripte.llm.prompts.prompt_manager import build_prompt, call_openai, configure_logging, save_responses_csv, load_filtered_json


def run_prompting(
    client: OpenAI,
    logger,
    instruction_text: str,
    data_dict: dict,
    model_conf: dict,
    model_key: str,
    prompt_version: str) -> pd.DataFrame:

    """
    Runs the prompting process for each entry in `data_dict`, constructing the prompt and calling the OpenAI model. 
    Returns a DataFrame with two columns: 'key' and <model_key>_<prompt_version>.
    """
    start_time = time.time()
    logger.info(f"Prompting mit LLM: {model_key}")

    combined_key = f"{model_key}_{prompt_version}"
    responses = []

    total_items = len(data_dict)
    for idx, (surrogate_id, wohnung) in enumerate(data_dict.items(), start=1):
        logger.info(f"[{idx}/{total_items}] Verarbeite Wohnung {surrogate_id} ...")

        details_prompt = build_prompt(wohnung, prompt_version, include_mietpreis=False)

        response = call_openai(
            client=client,
            instruction=instruction_text,
            prompt=details_prompt,
            model_conf=model_conf,
            model_key=model_key
        )

        logger.info(f"[{idx}] Antwort: {response}")
        responses.append({
            "surrogate_id": surrogate_id,
            combined_key: response
        })

    df = pd.DataFrame(responses)
    end_time = time.time()
    logger.info(f"=== Skript beendet. Laufzeit: {end_time - start_time:.2f} Sekunden ===")
    return df


def abc_prompting(
        client: OpenAI,
        models_config: dict, 
        prompt_versions: list, 
        instruction_text: str, 
        filtered_json: dict, 
        output_logging_path: str,
        output_response_path: str) -> list:
    """
    Encapsulates the loop over all models and prompt versions, returning a list of DataFrames (one per model/prompt_version combination).
    """
    
    for model_key, model_conf in models_config.items():
        df_combined = pd.DataFrame()

        for version in prompt_versions:
            # Configure logging for each (model_key, version) run
            logger = configure_logging(output_logging_path, version, model_key)

            # Run prompting
            df_model = run_prompting(
                client=client,
                logger=logger,
                instruction_text=instruction_text,
                data_dict=filtered_json,
                model_conf=model_conf,
                model_key=model_key,
                prompt_version=version
            )

            # Then merge it into df_combined on 'key'
            if df_combined.empty:
                # If this is the first iteration, just set df_combined to df_model
                df_combined = df_model

            else:
                # Outer join in case one run produced a subset of keys
                df_combined = pd.merge(df_combined, df_model, on="surrogate_id", how="outer")


        save_responses_csv(
            df=df_combined,
            base_dir=output_response_path,
            model_name=model_key,
            prompt_version="abc"
        )
        
    return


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
