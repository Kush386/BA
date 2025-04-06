import json
import yaml


def build_prompt(wohnung: dict, scope: str, include_mietpreis: bool = True) -> str:
    """
    Erzeugt einen String basierend auf den gewünschten Merkmalen ('a', 'ab', 'ac', 'abc').
    
    wohnung: dict - Ein einzelner Eintrag aus deinem JSON (z.B. wohnungen_json[0])
    scope: str    - Kann 'a', 'ab', 'ac' oder 'abc' sein. 
                    'a': nur Wohnungsmerkmale
                    'ab': Wohnungs- + Gemeindemerkmale
                    'ac': Wohnungs- + Umgebungsmerkmale
                    'abc': Wohnungs- + Gemeinde- + Umgebungsmerkmale
    include_mietpreis: bool - Wenn True, werden die Felder "Mietpreis in CHF" und 
                    "Mietpreis pro Quadratmeter Wohnfläche in CHF" im Prompt enthalten.
                    Andernfalls (False) werden sie entfernt.
    
    Returns: str - Aufbereiteter String, der die gewünschten Merkmale enthält.
    """
    
    # Definiere, welche Bereiche für den jeweiligen scope berücksichtigt werden.
    scope_map = {
        "a":   ["Wohnungsmerkmale"],
        "ab":  ["Wohnungsmerkmale", "Gemeindemerkmale"],
        "ac":  ["Wohnungsmerkmale", "Individuelle_Umgebungsmerkmale"],
        "abc": ["Wohnungsmerkmale", "Gemeindemerkmale", "Individuelle_Umgebungsmerkmale"]
    }
    
    sections_to_include = scope_map.get(scope, [])
    # Falls include_mietpreis False ist, werden die beiden Mietpreis-Felder entfernt.
    removal_keys = set() if include_mietpreis else {"Mietpreis in CHF", "Mietpreis pro Quadratmeter Wohnfläche in CHF"}
    
    # Aufbau des Prompt-Strings
    lines = []
    for section in sections_to_include:
        if section in wohnung:
            lines.append(f"{section}:")
            for key, value in wohnung[section].items():
                if key in removal_keys:
                    continue
                lines.append(f"  {key}: {value}")
            lines.append("")  # Leerzeile zur Trennung
    
    prompt_str = "\n".join(lines)
    return prompt_str


def call_model(client, prompt: str, llm_settings: dict, active_model_key: str) -> str:
    """
    Führt eine Chat Completion für das übergebene Modell aus.
    
    :param client: Instanz des Groq-Clients
    :param prompt: Prompt-Text für die Chat Completion
    :param llm_config: Dict mit Modelldaten (model, temperature, etc.)
    :return: Die Antwort des Modells (als String).
    """
    response = client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model = active_model_key,
        temperature = llm_settings["temperature"],
        top_p = llm_settings["top_p"],
        max_tokens = llm_settings["max_tokens"],
        stop = llm_settings["stop"],
    )

    # Antwort aus dem ersten Completion-Eintrag extrahieren
    answer = response.choices[0].message.content.strip()
    # Entferne Hochkommas (z.B. in 1'200 -> 1200)
    answer = answer.replace("'", "")
    # Antwort aus dem ersten Completion-Eintrag extrahieren
    return answer



if __name__ == "__main__":
    # YAML-Konfigurationsdatei laden
    with open("skripte/llm/config/config.yaml", "r") as file:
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
        prompt_text_include = build_prompt(wohnung, "a", include_mietpreis=True)
        print("Prompt (Mietpreis enthalten):")
        print(prompt_text_include)
        
        # Prompt ohne Mietpreis-Felder (include_mietpreis=False)
        prompt_text_exclude = build_prompt(wohnung, "a", include_mietpreis=False)
        print("Prompt (Mietpreis entfernt):")
        print(prompt_text_exclude)
    else:
        print("Keine Wohnungsdaten gefunden.")
