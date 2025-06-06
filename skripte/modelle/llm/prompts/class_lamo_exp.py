import pandas as pd
import yaml
import os

# 1. Konfiguration laden
with open("skripte/modelle/llm/config.yaml", "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

csv_path = config["data"]["bereinigt"]
repr_path = os.path.join(config["output"]["class_repr"], "class_repr_lampo.csv")

# 2. Daten einlesen
df_all = pd.read_csv(csv_path)
df_repr = pd.read_csv(repr_path)

# 3. Merge auf Basis surrogate_id
df_repr_merged = df_repr.merge(df_all, on="surrogate_id", how="left")

# 4. Übersicht: numerische Verteilungen
numeric_cols = df_repr_merged.select_dtypes(include=["number"]).columns.drop("surrogate_id")

desc_stats = df_repr_merged[numeric_cols].describe().T
desc_stats["range"] = desc_stats["max"] - desc_stats["min"]
desc_stats = desc_stats[["mean", "std", "min", "25%", "50%", "75%", "max", "range"]]

# 5. Übersicht: kategoriale Attribute
categorical_cols = df_repr_merged.select_dtypes(include=["object", "category"]).columns.tolist()

cat_summary = {
    col: df_repr_merged[col].value_counts()
    for col in categorical_cols
}

# 6. Ausgabe
print(">>> Statistische Kennzahlen (numerisch):\n")
print(desc_stats.round(2))

print("\n>>> Kategoriale Verteilung:\n")
for col, dist in cat_summary.items():
    print(f"\n{col}:")
    print(dist)

# Optional: nach Preis sortieren für Übersicht
print("\n>>> Übersicht der Repräsentanten nach Preisklasse:")
print(df_repr_merged[["price_class", "preis", "kanton", "typologie_9"]].sort_values("price_class"))


# Bauperioden von Objekten im Kanton Zürich ausgeben
bauperioden_zuerich = df_all[df_all["kanton"] == "zh"]["bauperiode"]

print("\n>>> Bauperioden im Kanton Zürich:")
print(bauperioden_zuerich.value_counts().sort_index())

