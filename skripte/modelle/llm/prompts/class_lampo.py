import yaml
import pandas as pd
import numpy as np
import os
from sklearn.preprocessing import StandardScaler
import json
import faiss


def config_yaml(path:str):
    # 1) Gesamtkonfiguration laden
    with open(path, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)
    
    return config


def nearest_to_centroid(df_num: pd.DataFrame) -> int:
    """
    Gibt den Index (bzw. die Position) des Vektors zurück, der dem
    Gesamt‑Zentroid (L2‑Distanz) am nächsten liegt.

    Args:
        vectors: 2‑D‑NumPy‑Array (n_samples × n_features)

    Returns:
        int: Position des repräsentativen Vektors im übergebenen Array
    """

    # Z‑Standardisierung (innerhalb der Klasse)
    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(df_num).astype("float32")
    

    centroid = train_scaled.mean(axis=0, dtype="float32").reshape(1, -1)

    index = faiss.IndexFlatL2(df_num.shape[1])
    index.add(train_scaled.astype("float32"))

    _, nn = index.search(centroid, 1)
    return int(nn[0][0])


def add_price_class(
    df_path: str,
    price_col: str = "preis",
    first_lower_exclusive: int = 250,
    last_upper_inclusive: int = 8000,
    width: int = 250,
    class_col: str = "price_class",
):
    """Erzeugt diskrete Preisklassen in 250‑€‑Schritten.

    Klasse 1: 251–500, Klasse 2: 501–750 … bis 8 000.
    Unter 251 € oder über 8 000 € → NaN.
    """
    df = pd.read_csv(df_path)
    df["surrogate_id"] = df["surrogate_id"].astype("Int64")

    edges = list(range(first_lower_exclusive, last_upper_inclusive + 1, width))
    labels = list(range(1, len(edges)))

    df[class_col] = (
        pd.cut(
            df[price_col],
            bins=edges,
            labels=labels,
            right=True,          # rechte Kante inklusiv
            include_lowest=False # 250 selbst NICHT einschließen
        )
        .astype("Int64")
    )

    df = df[df["split_5000"] == "train"].copy()
    df.drop(columns=["split_5000"], inplace=True, errors="ignore")
    df.reset_index(drop=True, inplace=True)

    return df


def select_columns_from_json(json_data:json, df:pd.DataFrame):
     # Featureliste laut Prompt‑JSON
    feature_cols   = [k for group in json_data.values() for k in group]
    existing_cols  = [c for c in feature_cols if c in df.columns]

    df_filtered = df[existing_cols].copy()

    return df_filtered


def create_dummies(df, dummies:list):
    df= pd.get_dummies(df, columns=dummies)
    bool_cols = df.select_dtypes("bool").columns
    df[bool_cols] = df[bool_cols].astype(float)

    # Nur numerische Spalten & konstante Spalten kicken
    df_num = df.select_dtypes("number")
    df_num = df_num.loc[:, df_num.std() > 0]

    return df_num



def main():
    # Paths
    config = config_yaml("skripte/modelle/llm/config.yaml")
    json_file_path = config["prompts"]["abc_einteilung"]
    csv_file_path = config["data"]["bereinigt"]
    class_repr_path = config["output"]["class_repr"]


    # 2) Dateien einlesen
    with open(json_file_path, "r", encoding="utf-8") as f:
        json_data = json.load(f)

    # 3) Preisklasse hinzufügen
    df_class = add_price_class(csv_file_path, price_col="preis")


    # 4) Klasse → DataFrame‑Mapping
    class_dfs = {
        int(cls): df_class[df_class["price_class"] == cls].copy()
        for cls in df_class["price_class"].dropna().unique()
    }

    class_dfs = dict(sorted(class_dfs.items()))

    # Sammlung für Repräsentanten
    repr_data = []

    # 5) Pro Klasse den repräsentativen Datensatz bestimmen
    for cls, df in class_dfs.items():

        # Surrogate‑IDs separat sichern (bleibt unverändert durch One‑Hot‑Encoding)
        surrogate_ids = df["surrogate_id"].to_numpy()

        df_filtered = select_columns_from_json(json_data=json_data, df=df)

        dummy_cols  = [
            "wärmeerzeuger_heizung",
            "wärmeerzeuger_warmwasser",
            "typologie_9",
            "kanton",
        ]

        df_num = create_dummies(df=df_filtered, dummies=dummy_cols)

        # Position des Repräsentanten bestimmen
        repr_pos = nearest_to_centroid(df_num)
        repr_sid = surrogate_ids[repr_pos]

        # Repräsentative Zeile zurück in Trainings‑DataFrame suchen
        repr_row = df.loc[df["surrogate_id"] == repr_sid]

        
        repr_data.append({"surrogate_id": int(repr_sid),
                          "price_class":  int(cls)})

        """"
        print(f"\n--- Klasse {cls} ---")
        print("Surrogate-ID:", repr_sid)
        print("Kanton:     ", repr_row["kanton"].iloc[0])
        print("Preis:      ", repr_row["preis"].iloc[0])
        print("Typologie:  ", repr_row["typologie_9"].iloc[0])
        """

    # 6) Speichern
    df_repr = pd.DataFrame(repr_data)

    filename = "class_repr_lampo.csv"
    output_path = os.path.join(class_repr_path, filename)
    df_repr.to_csv(output_path, index=False)


if __name__ == "__main__":
    main()

