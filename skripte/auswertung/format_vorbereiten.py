import pandas as pd
import os
from glob import glob
from functools import reduce
from typing import List, Optional

def merge_csv_folder(
    folder_path: str,
    selected_columns: Optional[List[str]] = None,
    output_path: Optional[str] = None,
    how: str = "outer"
) -> pd.DataFrame:
    """
    Liest alle CSV-Dateien in folder_path ein,
    merged sie über 'surrogate_id' und gibt den DataFrame zurück.
    Wenn selected_columns angegeben, werden nur diese Spalten übernommen.
    Speichert das Ergebnis nach output_path, falls übergeben.
    """
    pattern = os.path.join(folder_path, "*.csv")
    csv_files = glob(pattern)
    if not csv_files:
        raise FileNotFoundError(f"Keine CSV-Dateien gefunden in {folder_path!r}")
    
    dfs = []
    for fp in csv_files:
        df = pd.read_csv(fp)
        if "surrogate_id" not in df.columns:
            raise KeyError(f"'surrogate_id' fehlt in {fp!r}")
        dfs.append(df)
    
    merged = reduce(
        lambda left, right: pd.merge(left, right, on="surrogate_id", how=how),
        dfs
    )
    
    if selected_columns is not None:
        missing = set(selected_columns) - set(merged.columns)
        if missing:
            raise KeyError(f"Folgende Spalten fehlen im gemergten DataFrame: {missing}")
        merged = merged[selected_columns]
    
    if output_path:
        merged.to_csv(output_path, index=False)
        print(f"Gespeichert: {output_path}")
    
    return merged


if __name__ == "__main__":
    folder = r"data\immobilienschätzungen\regression\llm\gemma3\merge"
    out_csv = r"data\immobilienschätzungen\regression\llm\gemma3\embedding_abc_anzahl.csv"

    # 1) Merge ohne Spalten-Filter
    df_merged = merge_csv_folder(
        folder_path=folder,
        selected_columns=None,      # <-- hier None, damit alle Spalten im Ergebnis landen
        output_path=None,           # <-- Optional das erste Speichern auslassen
        how="inner"
    )

    # 2) Umbenennen
    df_merged.rename(
        columns={"response_embedding": "response_embedding_5"},
        inplace=True
    )

    # 3) Jetzt erst selektieren und speichern
    cols_final = [
        "surrogate_id",
        "response_embedding_3",
        "response_embedding_5",
        "response_embedding_10"
    ]
    df_final = df_merged[cols_final]
    df_final.to_csv(out_csv, index=False)
    print(df_final.head())
    