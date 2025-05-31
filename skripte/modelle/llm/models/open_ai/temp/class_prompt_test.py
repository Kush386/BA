import pandas as pd
import ast
import math
from typing import List, Any


def get_base_class(base_results_df: pd.DataFrame, surrogate_id: Any) -> int:
    """
    Berechnet für eine gegebene surrogate_id:
      1) Parsen der Spalte 'response_embedding'
      2) Mittelwertbildung der numerischen Werte
      3) Zuordnung in Klassen 1–31, wobei
         Klasse k  <=>  (k*250) < Preis ≤ ((k+1)*250)

    Args:
        base_results_df: DataFrame mit Spalten ['surrogate_id','response_embedding']
        surrogate_id:   Zu suchender Key

    Returns:
        int: Klasse in [1 … 31]
    """
    row = base_results_df.loc[base_results_df['surrogate_id'] == surrogate_id]
    if row.empty:
        raise ValueError(f"surrogate_id {surrogate_id} nicht gefunden.")
    values = ast.literal_eval(row.iloc[0]['response_embedding'])
    mean_price = sum(map(float, values)) / len(values)

    # Fix: -1, damit 1950 -> ceil(1950/250)=8 → 8-1 = 7
    cls = math.ceil(mean_price / 250) - 1
    cls = max(1, min(cls, 31))
    return cls


def get_surrogate_ids_for_context(
    base_class: int,
    class_repr_df: pd.DataFrame,
    window: int = 4
) -> List[Any]:
    """
    Wählt aus dem class_repr_df für eine Base-Klasse bis zu `window` Nachbarn unterhalb
    und oberhalb sowie die Base-Klasse selbst aus (insgesamt bis zu 2*window+1 IDs).

    Args:
        base_class:     Integer zwischen 1 und max(class_repr_df['class'])
        class_repr_df:  DataFrame mit Spalten ['surrogate_id','class']
        window:         Anzahl der Nachbarn unter/oberhalb (Standard 4)

    Returns:
        List[Any]: Liste der ausgewählten surrogate_ids, sortiert nach Klasse aufsteigend
    """
    # Sicherstellen, dass base_class in den Grenzen liegt
    # Grenzen bestimmen, damit wir nicht unter Klasse 1 oder über die max-Klasse hinausgehen

    min_class = class_repr_df['price_class'].min()
    max_class = class_repr_df['price_class'].max()
    lower = max(min_class, base_class - window)
    upper = min(max_class, base_class + window)

    # Nur Klassen im gültigen Intervall [lower, upper]
    df = class_repr_df.copy()
    df = df[df['price_class'].between(lower, upper)]

    # Abstand zur Base-Klasse berechnen und sortieren
    df['dist'] = (df['price_class'] - base_class).abs()
    df = df.sort_values(['dist', 'price_class']).head(2*window + 1)

    # Endgültig nach Klasse aufsteigend ausgeben
    df = df.sort_values('price_class')
    return df['price_class'].tolist()




# CSVs laden
base_results_df = pd.read_csv("data/immobilienschätzungen/llm/gpt-4o-mini/embedding_abc_5.csv")
class_repr_df   = pd.read_csv("skripte/modelle/llm/prompts/prompt_templates/class_repr_lampo.csv")

# Beispiel surrogate_id
sur_id = 1491

# 1) Basisklasse berechnen
base_cls = get_base_class(base_results_df, sur_id)
print(f"Surrogate {sur_id} → Klasse {base_cls}")

# 2) Kontext-IDs holen
context_ids = get_surrogate_ids_for_context(base_cls, class_repr_df, window=4)
print("Kontext-Surrogate-IDs:", context_ids)










