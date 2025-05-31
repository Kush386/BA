import yaml
import time
import pandas as pd
import os
import torch
import re
from transformers import AutoTokenizer, Gemma3ForCausalLM


from utils import (
    build_prompt, 
    call_gemma,
    configure_logging, 
    save_responses_csv, 
    load_filtered_json, 
    filter_existing_data, 
    load_fewshot_wohnungen,
    format_final_prompt,
    build_experiment_path)


def run_prompting(
    model,
    tokenizer,
    logger,
    instruction_zero: str,
    instruction_few: str,
    prompt_versions: list,
    abc_variante: str,
    json_path: str,
    csv_path: str,
    few_shot_path: str,
    few_shot_length: int,
    active_prompt_version: str,
    filename: str) -> pd.DataFrame:

    """
    Runs the prompting process for each entry in `data_dict`, constructing the prompt and calling the OpenAI model. 
    Returns a DataFrame with two columns: 'key' and <model_key>_<prompt_version>.
    """
    
    start_time = time.time()

    # Daten einlesen fürs prompting
    all_json, test_json = load_filtered_json(json_path=json_path, csv_path=csv_path)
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
                final_prompt = format_final_prompt(instruction_text= instruction_few, fewshot_prompts=fewshot_prompts, anchor_prompt=anchor_prompt)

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
                model,
                tokenizer,
                prompt=final_prompt,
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
        model,
        tokenizer,
        prompt: dict, 
        max_retries: int = 200) -> int:
    """
    Ruft call_openai auf und gibt nur dann eine Ganzzahl zurück, 
    wenn die Antwort tatsächlich ausschließlich aus Ziffern besteht.
    Wiederholt den Aufruf (max. max_retries mal), falls das nicht der Fall ist.
    """
    for attempt in range(max_retries):
        response = call_gemma(
            model=model,
            tokenizer=tokenizer,
            prompt=prompt,
        )

        print(f"Versuch: {attempt} → Antwort: {response}")
        
        # Prüfen, ob Antwort eine reine Ganzzahl ist (z.B. "2500")
        if isinstance(response, int):
            return response

    return response


def main():
    # -------------------------------------------
    # config File einlesen und Variabeln zuweisen
    # -------------------------------------------
    with open("config.yaml", "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    # PROMPTS
    instruction_zero = config["prompt_templates"]["instruction_zero"]
    instruction_few = config["prompt_templates"]["instruction_few"]
    
    # Variationen
    active_prompt_version = config["active_variation"]
    prompt_versions = config["prompt_variationen"][active_prompt_version]
    abc_variante = config["abc_variante"]
    few_shot_variation = config["few_shot_variation"]
    few_shot_length = config["few_shot_length"] 
    method = config["method"]

    # Pfade
    path_abc_json = config["prompts"]["abc_json"]
    few_shot_path = config["prompts"]["few_shots"]
    path_bereinigt = config["data"]["bereinigt"]
    output_response_path = config["output"]["response_path"]
    output_logging_path = config["output"]["logging_path"]

    # -------------------------------------------
    # Model configurieren
    # -------------------------------------------
    print("Lade Modell und Tokenizer ...")
    model_name = "google/gemma-3-4b-it"
    token = os.getenv("GEMMA3_TOKEN")

    model = Gemma3ForCausalLM.from_pretrained(
        model_name,
        token=token,
        torch_dtype=torch.float32,
        attn_implementation="eager"
    ).eval().to("cuda")

    tokenizer = AutoTokenizer.from_pretrained(
        model_name,
        token=token
    )

    # torch.backends.cuda.enable_flash_sdp(False)
    # torch.backends.cuda.enable_mem_efficient_sdp(False)
    # torch.backends.cuda.enable_math_sdp(False)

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
    

    # Configure logging for each (model_key, version) run
    logger = configure_logging(
        base_dir=output_logging_path, 
        prompt_version=active_prompt_version, 
        )
    
    # Filenamen zusammenbasteln
    filename = build_experiment_path(
        base_dir=output_response_path,
        active_prompt_version=active_prompt_version,
        abc_variante=abc_variante,
        method=method,
        few_shot_variation=few_shot_variation,
        few_shot_length=few_shot_length
    )
    
    # Run prompting
    run_prompting(
        model=model,
        tokenizer=tokenizer,
        logger=logger,
        instruction_zero=instruction_zero,
        instruction_few=instruction_few,
        prompt_versions=prompt_versions,
        abc_variante=abc_variante,
        json_path=path_abc_json,
        csv_path=path_bereinigt,
        few_shot_path=few_shot_path,
        few_shot_length=few_shot_length,
        active_prompt_version=active_prompt_version,
        filename=filename
    )
    

if __name__ == "__main__":
    main()
