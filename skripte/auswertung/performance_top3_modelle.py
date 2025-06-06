import pandas as pd
import matplotlib.pyplot as plt
import textwrap
import json
import config

pd.set_option('display.max_rows', 100)

JSON_SHAP = "data/meta_daten/abc_einteilung_shap.json"

def load_and_prepare_model_data():
    model_column_map = {
        "xgboost": "prediction_abc",
        "faiss": "k10_weighted_mean",
        "gpt_4o_mini": "mean"
    }

    dfs = []
    for model, col in model_column_map.items():
        path = config.FILE_PATHS.get(model)
        if path is None:
            print(f"❌ Pfad für {model} nicht gefunden.")
            continue

        try:
            df = pd.read_csv(path, usecols=["surrogate_id", col])
            df = df.rename(columns={col: model})
            dfs.append(df)
            print(f"✅ {model} geladen mit Spalte '{col}' → '{model}'")
        except Exception as e:
            print(f"⚠️ Fehler bei {model}: {e}")

    if not dfs:
        print("Keine Modellvorhersagen geladen.")
        return None

    df_merged = dfs[0]
    for df in dfs[1:]:
        df_merged = pd.merge(df_merged, df, on="surrogate_id", how="inner")

    try:
        with open(JSON_SHAP, "r", encoding="utf-8") as f:
            shap_dict = json.load(f)
    except Exception as e:
        print(f"⚠️ Fehler beim Einlesen der JSON-Datei: {e}")
        return None

    all_keys = []
    for group in shap_dict.values():
        all_keys.extend(group.keys())

    all_keys = list(set(all_keys))
    required_columns = ["surrogate_id", "preis", "bauperiode", "anzahl_geschosse", "kanton"] + all_keys

    try:
        df_immo = pd.read_csv(config.IN_IMMO_PATH, usecols=required_columns)
    except Exception as e:
        print(f"⚠️ Fehler beim Einlesen von Immobiliendaten: {e}")
        return None

    numeric_df = df_immo.select_dtypes(include="number")
    numeric_features = [
        col for col in numeric_df.columns
        if col not in ["preis", "surrogate_id", "longitude_4326", "latitude_4326"]
    ]

    df_final = pd.merge(df_merged, df_immo, on="surrogate_id", how="inner")

    return df_final, numeric_features


def analyse_feature_quantile_mittelwerte(df, features):
    model_list = ["xgboost", "faiss", "gpt_4o_mini"]
    ergebnisse = []

    for model in model_list:
        perc_error_col = f"{model}_perc_error"
        df[perc_error_col] = (df[model] - df["preis"]).abs() / df["preis"]

        q_05 = df[perc_error_col].quantile(0.05)
        q_95 = df[perc_error_col].quantile(0.95)

        df_best = df[df[perc_error_col] <= q_05]
        df_middle = df[(df[perc_error_col] > q_05) & (df[perc_error_col] < q_95)]
        df_worst = df[df[perc_error_col] >= q_95]

        for feature in features:
            mean_05 = df_best[feature].mean()
            mean_50 = df_middle[feature].mean()
            mean_95 = df_worst[feature].mean()

            if mean_50 != 0:
                abw_05 = ((mean_05 - mean_50) / mean_50) * 100
                abw_95 = ((mean_95 - mean_50) / mean_50) * 100
            else:
                abw_05 = None
                abw_95 = None

            ergebnisse.append({
                "Modell": model,
                "Feature": feature,
                "mean_0.05": round(mean_05, 2),
                "mean_0.05_0.95": round(mean_50, 2),
                "mean_0.95": round(mean_95, 2),
                "abweichung_0.05_rel": round(abw_05, 2) if abw_05 is not None else None,
                "abweichung_0.95_rel": round(abw_95, 2) if abw_95 is not None else None
            })

    df_result = pd.DataFrame(ergebnisse)
    print("\n📊 Quantilbasierte Mittelwerte je Feature:")
    print(df_result)


def analyse_mape_nach_bauperiode(df):
    model_list = ["xgboost", "faiss", "gpt_4o_mini"]
    ergebnisse = []

    for model in model_list:
        df[f"{model}_perc_error"] = (df[model] - df["preis"]).abs() / df["preis"]

        grouped = df.groupby("bauperiode").agg(
            MAPE=(f"{model}_perc_error", "mean"),
            Anzahl_Wohnungen=("surrogate_id", "count")
        ).reset_index()

        grouped["Modell"] = model
        ergebnisse.append(grouped)

    df_mape = pd.concat(ergebnisse, ignore_index=True)[["Modell", "bauperiode", "MAPE", "Anzahl_Wohnungen"]]
    df_mape["MAPE"] = (df_mape["MAPE"] * 100).round(2)

    print("\n📊 MAPE nach Bauperiode mit Fallzahl:")
    print(df_mape)



def analyse_mape_nach_geschosshöhe(df):
    model_list = ["xgboost", "faiss", "gpt_4o_mini"]

    def geschoss_kategorie(x):
        if x <= 4:
            return "1–4"
        else:
            return "5+"

    df["geschossklasse"] = df["anzahl_geschosse"].apply(geschoss_kategorie)

    ergebnisse = []

    for model in model_list:
        df[f"{model}_perc_error"] = (df[model] - df["preis"]).abs() / df["preis"]

        grouped = df.groupby("geschossklasse").agg(
            MAPE=(f"{model}_perc_error", "mean"),
            Anzahl_Wohnungen=("surrogate_id", "count")
        ).reset_index()

        grouped["Modell"] = model
        ergebnisse.append(grouped)

    df_mape = pd.concat(ergebnisse, ignore_index=True)[["Modell", "geschossklasse", "MAPE", "Anzahl_Wohnungen"]]
    df_mape["MAPE"] = (df_mape["MAPE"] * 100).round(2)

    print("\n📊 MAPE nach Anzahl Geschosse (1–4 vs. 5+) mit Fallzahl:")
    print(df_mape)


def analyse_mape_nach_kanton(df):
    model_list = ["xgboost", "faiss", "gpt_4o_mini"]
    ergebnisse = []

    for model in model_list:
        df[f"{model}_perc_error"] = (df[model] - df["preis"]).abs() / df["preis"]

        grouped = df.groupby("kanton").agg(
            MAPE=(f"{model}_perc_error", "mean"),
            Anzahl_Wohnungen=("surrogate_id", "count")
        ).reset_index()

        grouped["Modell"] = model
        ergebnisse.append(grouped)

    df_mape = pd.concat(ergebnisse, ignore_index=True)[["Modell", "kanton", "MAPE", "Anzahl_Wohnungen"]]
    df_mape["MAPE"] = (df_mape["MAPE"] * 100).round(2)

    print("\n📊 MAPE nach Kanton:")
    print(df_mape)


def analyse_und_plot_mape_nach_typologie(df):
    import matplotlib.pyplot as plt

    model_list = ["xgboost", "faiss", "gpt_4o_mini"]
    ergebnisse = []

    for model in model_list:
        perc_error_col = f"{model}_perc_error"
        df[perc_error_col] = (df[model] - df["preis"]).abs() / df["preis"]

        grouped = df.groupby("typologie_9").agg(
            MAPE=(perc_error_col, "mean"),
            Anzahl_Wohnungen=("surrogate_id", "count")
        ).reset_index()
        grouped["Modell"] = model
        ergebnisse.append(grouped)

    df_result = pd.concat(ergebnisse, ignore_index=True)
    df_result["MAPE"] = (df_result["MAPE"] * 100).round(2)

    # Tabelle ausgeben
    df_result_sorted = df_result.sort_values(by=["Modell", "typologie_9"])
    print("\n📊 MAPE nach Typologie und Modell mit Fallzahlen:")
    print(df_result_sorted)

    # Pivot-Tabelle für den Plot mit definierter Reihenfolge
    df_pivot = df_result.pivot(index="typologie_9", columns="Modell", values="MAPE")
    df_pivot = df_pivot[["xgboost", "gpt_4o_mini", "faiss"]]  # gewünschte Balkenreihenfolge
    df_pivot = df_pivot.sort_index()

    # Zweizeilige Labels erzeugen mit etwa gleicher Wortzahl
    def wrap_label(label):
        words = label.split()
        if len(words) < 2:
            return label
        half = (len(words) + 1) // 2
        return "\n".join([" ".join(words[:half]), " ".join(words[half:])])

    yticklabels = [wrap_label(label) for label in df_pivot.index]

    # Plot
    fig, ax = plt.subplots(figsize=(10, 8))
    colors = ["green", "orange", "blue"]  # Reihenfolge wie Balken
    df_pivot.plot(kind="barh", ax=ax, color=colors)

    ax.set_xlabel("MAPE [%]")
    ax.set_ylabel("Typologie")
    ax.set_yticks(range(len(yticklabels)))
    ax.set_yticklabels(yticklabels)

    # Legende in gewünschter Reihenfolge: Faiss, GPT-4o-mini, XGBoost
    handles, _ = ax.get_legend_handles_labels()
    ax.legend(
        [handles[2], handles[1], handles[0]],  # neue Reihenfolge
        ["FAISS", "GPT-4o-mini", "XGBoost"],
        title="Modell"
    )

    plt.grid(axis="x", linestyle="--", linewidth=0.5)
    plt.tight_layout()
    plt.show()

    return df_result_sorted


if __name__ == "__main__":
    df_data = load_and_prepare_model_data()
    if df_data is not None:
        df, numeric_features = df_data
        analyse_feature_quantile_mittelwerte(df, numeric_features)
        analyse_mape_nach_bauperiode(df)
        analyse_mape_nach_geschosshöhe(df)
        analyse_mape_nach_kanton(df)
        analyse_und_plot_mape_nach_typologie(df)

