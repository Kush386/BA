import pandas as pd
import yaml
import json
import os


def load_and_process_data(json_file_path: str, csv_file_path: str) -> pd.DataFrame:
    """
    Liest die JSON- und CSV-Datei ein, verarbeitet die Daten und gibt ein DataFrame zurück.
    
    Die Funktion führt folgende Schritte aus:
    1. Liest die JSON-Datei ein, die die Gruppierungen bzw. Spaltennamen definiert.
    2. Liest die CSV-Datei ein.
    3. Selektiert die Spalten aus der CSV-Datei gemäß den in der JSON definierten Gruppen.
    4. Ergänzt das DataFrame um die Spalten 'surrogate_id' und 'split_5000'.
    5. Erzeugt Dummy-Variablen für die Spalten 
       'wärmeerzeuger_heizung', 'wärmeerzeuger_warmwasser', 'typologie_9' und 'kanton'.
    
    Parameter:
        json_file_path (str): Pfad zur JSON-Datei mit den Spaltendefinitionen.
        csv_file_path (str): Pfad zur CSV-Datei mit den Rohdaten.
    
    Returns:
        pd.DataFrame: Das verarbeitete DataFrame mit Dummy-Variablen.
    """
    # JSON-Daten einlesen
    with open(json_file_path, "r", encoding="utf-8") as f:
        json_data = json.load(f)
    
    # CSV-Daten einlesen
    df = pd.read_csv(csv_file_path, encoding="utf-8")
    
    # Auswahl der Spalten, die in der JSON definiert sind
    columns_to_select = [key for group in json_data.values() for key in group]
    df_filtered = df[columns_to_select].copy()
    
    # Hinzufügen der zusätzlichen Spalten aus dem Original-DataFrame
    df_filtered["surrogate_id"] = df["surrogate_id"]
    df_filtered["split_5000"] = df["split_5000"]
    
    # Dummy-Variablen für die spezifizierten kategorialen Spalten erstellen
    dummy_columns = ['wärmeerzeuger_heizung', 'wärmeerzeuger_warmwasser', 'typologie_9', 'kanton']
    df_final = pd.get_dummies(df_filtered, columns=dummy_columns)
    
    return df_final


def train_test_split(df, split_column="split_5000", train_label="train", test_label="test"):
    """
    Split the DataFrame into train and test sets based on the given `split_column`.
    By default, uses 'split_5000' with 'train'/'test' labels.
    """
    df_train = df[df[split_column] == train_label].copy()
    df_test = df[df[split_column] == test_label].copy()
    
    # Drop the split column if it is no longer needed
    df_train.drop(columns=[split_column], inplace=True, errors='ignore')
    df_test.drop(columns=[split_column], inplace=True, errors='ignore')

    # Entferne Index
    df_train.reset_index(drop=True, inplace=True)
    df_test.reset_index(drop=True, inplace=True)

    return df_train, df_test


def build_and_save_results(df_test, df_train, indices, output_json_path, filename):
    """
    Given the test set, train set, and the neighbor indices from FAISS,
    build a dictionary mapping each test surrogate_id to its neighbors'
    surrogate_ids.
    """
    result_dict = {}
    for i, row in df_test.iterrows():
        test_surrogate_id = int(row["surrogate_id"])
        neighbor_indices = indices[i]
        
        # Retrieve neighbor surrogate_ids
        neighbor_surrogates = df_train.iloc[neighbor_indices]["surrogate_id"].tolist()
        
        result_dict[str(test_surrogate_id)] = neighbor_surrogates
    
    output_path = os.path.join(output_json_path, filename)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result_dict, f, indent=2, ensure_ascii=False)

    print(f"Neighbors saved to '{output_path}'.")

    return 


def build_and_save_results_with_distances(
    df_test,
    df_train,
    indices,
    distances,
    output_json_path,
    filename
):
    """
    Given the test set, train set, neighbor indices from FAISS and the
    corresponding distances array, build a dictionary mapping each test
    surrogate_id to a list of dicts with 'surrogate_id' and 'distance'.
    Saves to filename_with_distances.json and returns the dict.
    """
    result_dict = {}

    # Für jeden Test-Datensatz
    for i, row in df_test.iterrows():
        test_surrogate_id = int(row["surrogate_id"])
        neighbor_positions = indices[i]

        # Baue Liste von {surrogate_id, distance}
        few_shots = [
            {
                "surrogate_id": int(df_train.iloc[pos]["surrogate_id"]),
                "distance": float(distances[i, idx])
            }
            for idx, pos in enumerate(neighbor_positions)
        ]

        result_dict[str(test_surrogate_id)] = few_shots

    # Dateiname anpassen
    name, ext = os.path.splitext(filename)
    out_name = f"{name}_with_distances{ext}"
    output_path = os.path.join(output_json_path, out_name)

    # JSON speichern
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result_dict, f, indent=2, ensure_ascii=False)

    print(f"Results with distances saved to '{output_path}'.")
    return result_dict


if __name__ == "__main__":

    with open("skripte/llm/config.yaml", "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)
        # Pfade
        json_path = config["prompts"]["abc_einteilung"]
        csv_path = config["data"]["bereinigt"]

    # ----------------------------------------------
    # Funktionen testen
    # ----------------------------------------------

    # Einelesen
    df_processed = load_and_process_data(json_path, csv_path)
    print(df_processed.head())

    # Traintest split und skalieren
    df_train, df_test = train_test_split(df_processed, split_column="split_5000", train_label="train", test_label="test")


    print("Train shape:", df_train.shape)
    print("Test shape:", df_test.shape)