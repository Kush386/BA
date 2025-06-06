import os
import glob
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import geopandas as gpd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold
from sklearn.linear_model import RidgeCV
import config


def compute_metrics(df_results: pd.DataFrame, df_immo_subset: pd.DataFrame) -> (pd.DataFrame, int):
    """
    Berechnet für jede Vorherspalte die gängigen Metriken gegen den echten Preis.
    Gibt das Metrik-DataFrame und die Anzahl der verwendeten Datensätze zurück.
    """
    df_joined = pd.merge(df_results, df_immo_subset, on='surrogate_id', how='left')
    prediction_columns = [col for col in df_results.columns if col != 'surrogate_id']
    cols_to_check = prediction_columns + ['preis']
    df_joined[cols_to_check] = df_joined[cols_to_check].apply(pd.to_numeric, errors='coerce')
    df_joined = df_joined.dropna(subset=cols_to_check)
    used_records = df_joined.shape[0]

    metrics_data = []
    for col in prediction_columns:
        y_true = df_joined['preis']
        y_pred = df_joined[col]

        signed_errors = y_pred - y_true
        abs_errors = np.abs(signed_errors)

        percent_errors = 100 * signed_errors / y_true
        abs_percent_errors = 100 * abs_errors / y_true

        mse = mean_squared_error(y_true, y_pred)
        rmse = np.sqrt(mse)

        metrics_data.append({
            'Prompt': col,
            'R2': r2_score(y_true, y_pred),
            'MAE': mean_absolute_error(y_true, y_pred),
            'MSE': mse,
            'RMSE': rmse,
            'MAPE': np.mean(abs_percent_errors),
            'Std_Error': np.std(signed_errors),
            'Mean_Signed_Error': np.mean(signed_errors),
            'Mean_Absolute_Error': np.mean(abs_errors),
            'Mean_Signed_Percent_Error': np.mean(percent_errors),
            'Mean_Absolute_Percent_Error': np.mean(abs_percent_errors)
        })

    df_metrics = pd.DataFrame(metrics_data)
    df_metrics[df_metrics.select_dtypes(include=[np.number]).columns] = df_metrics.select_dtypes(include=[np.number]).round(2)
    return df_metrics, used_records


def compute_metrics_by_category(
    df_results: pd.DataFrame,
    df_immo: pd.DataFrame,
    out_base_path: str,
    categories: list,
    metric_name: str = config.DEFAULT_METRIC
):
    """
    Berechnet und visualisiert die gegebene Metrik nach den angegebenen Kategorien.
    Speichert die Plots im Unterordner 'plots' des übergebenen Ausgabe-Pfads.
    """
    # Merge mit den benötigten Spalten
    merge_cols = ['surrogate_id', 'preis'] + categories
    df_joined = pd.merge(df_results, df_immo[merge_cols], on='surrogate_id', how='left')

    # Spalten in numerische Typen umwandeln und fehlende Werte entfernen
    prediction_columns = [c for c in df_results.columns if c != 'surrogate_id']
    all_cols = prediction_columns + ['preis']
    df_joined[all_cols] = df_joined[all_cols].apply(pd.to_numeric, errors='coerce')
    df_joined = df_joined.dropna(subset=all_cols)

    # Plots-Ordner im RESULTS_OUTPUT_ROOT anlegen
    dir_name = os.path.dirname(out_base_path)
    plots_dir = os.path.join(dir_name, "plots")
    os.makedirs(plots_dir, exist_ok=True)

    # Basisnamen für die Dateinamen-Generierung
    base_name = os.path.basename(out_base_path)
    base_without_prefix = base_name.replace(".csv", "")

    for category in categories:
        if category not in df_joined.columns:
            print(f"Warnung: Kategorie '{category}' nicht gefunden. Überspringe.")
            continue

        # Metrik-Werte pro Prompt und Kategorie sammeln
        records = []
        for prompt in prediction_columns:
            for cat_value, grp in df_joined.groupby(category):
                if grp.empty:
                    continue

                # Fehler berechnen
                errs = grp[prompt] - grp['preis']

                # Gewünschte Metrik ermitteln
                if metric_name == 'MAPE':
                    val = np.mean(np.abs(errs / grp['preis'])) * 100
                elif metric_name == 'MAE':
                    val = mean_absolute_error(grp['preis'], grp[prompt])
                elif metric_name == 'MSE':
                    val = mean_squared_error(grp['preis'], grp[prompt])
                elif metric_name == 'RMSE':
                    val = np.sqrt(mean_squared_error(grp['preis'], grp[prompt]))
                elif metric_name == 'R2':
                    val = r2_score(grp['preis'], grp[prompt])
                else:
                    raise ValueError(f"Unbekannte Metrik: {metric_name}")

                records.append({
                    'Prompt': prompt,
                    category: cat_value,
                    metric_name: round(val, 2)
                })

        if not records:
            print(f"Keine Daten für Kategorie '{category}'. Überspringe Plot.")
            continue

        df_cat_metrics = pd.DataFrame(records)

        # Kantons‑Choroplethen-Karte
        if category == 'kanton':
            gdf = gpd.read_file(config.CANTON_SHAPEFILE)
            mapping = {
                'Zürich':'zh','Bern':'be','Luzern':'lu','Uri':'ur','Schwyz':'sz',
                'Obwalden':'ow','Nidwalden':'nw','Glarus':'gl','Zug':'zg',
                'Fribourg':'fr','Solothurn':'so','Basel-Stadt':'bs','Basel-Landschaft':'bl',
                'Schaffhausen':'sh','Appenzell Ausserrhoden':'ar','Appenzell Innerrhoden':'ai',
                'St. Gallen':'sg','Graubünden':'gr','Aargau':'ag','Thurgau':'tg',
                'Ticino':'ti','Vaud':'vd','Valais':'vs','Neuchâtel':'ne',
                'Genève':'ge','Jura':'ju'
            }
            gdf['kantonskuerzel'] = gdf['NAME'].map(mapping)

            for prompt in prediction_columns:
                df_map = (
                    df_cat_metrics[df_cat_metrics['Prompt'] == prompt]
                    .groupby('kanton')[metric_name]
                    .mean()
                    .reset_index()
                )
                df_plot = gdf.merge(
                    df_map,
                    left_on='kantonskuerzel',
                    right_on='kanton',
                    how='left'
                )

                fig, ax = plt.subplots(figsize=(8, 6), dpi=300)
                df_plot.plot(
                    column=metric_name,
                    ax=ax,
                    cmap='Blues',
                    edgecolor='white',
                    linewidth=0.5,
                    legend=True,
                    legend_kwds={'shrink': 0.6, 'label': metric_name},
                    missing_kwds={'color': 'lightgrey'}
                )
                ax.axis('off')
                filename = f"{config.METRIC_PREFIX}kanton_{base_without_prefix}_{prompt}.png"
                fig.savefig(os.path.join(plots_dir, filename), bbox_inches='tight')
                plt.close(fig)
            continue

        # Barplots für alle anderen Kategorien
        pivot = df_cat_metrics.pivot(index=category, columns='Prompt', values=metric_name)
        fig, ax = plt.subplots(figsize=(8, 6), dpi=300)

        if category == 'typologie_9':
            pivot.plot(kind='barh', ax=ax)
            ax.invert_yaxis()
            ax.set_xlabel(metric_name, fontsize=10)
        else:
            pivot.plot(kind='bar', ax=ax)
            ax.set_xlabel(category, fontsize=10)

        ax.tick_params(axis='both', labelsize=8)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.legend(title='Prompt', fontsize=8, title_fontsize=9, frameon=False)

        filename = f"{config.METRIC_PREFIX}{category}_{base_without_prefix}.png"
        fig.savefig(os.path.join(plots_dir, filename), bbox_inches='tight')
        plt.close(fig)


def compute_meta_model(result_files, df_immo_subset, selected_features, weight_threshold: float = 0.1):
    """
    Trainiert ein Meta-Modell (nested CV Ridge) auf Basis der angegebenen Features (Spaltennamen),
    verwendet nur Modelle mit exakt 5000 Datensätzen. Speichert Meta-Metriken, Feature-Gewichte und
    Kategorie-Plots im META_MODEL_OUTPUT-Ordner. Nur Features mit Gewicht >= `weight_threshold` Anteil
    werden am Ende berücksichtigt.
    """
    # 1) Alle Kandidaten-DataFrames sammeln
    meta_frames = []
    for file_path in result_files:
        df = pd.read_csv(file_path)
        df_joined = pd.merge(df, df_immo_subset, on='surrogate_id', how='left')
        pred_cols = [c for c in df.columns if c != 'surrogate_id']
        cols = pred_cols + ['preis']
        df_joined[cols] = df_joined[cols].apply(pd.to_numeric, errors='coerce')
        df_joined = df_joined.dropna(subset=cols)
        if df_joined.shape[0] != 1000:
            continue

        folder = os.path.basename(os.path.dirname(file_path))
        rename_map = {col: f"{folder}_{col}" for col in pred_cols}
        df_renamed = df_joined.rename(columns=rename_map)
        meta_frames.append(df_renamed[['surrogate_id', 'preis'] + list(rename_map.values())])

    if not meta_frames:
        print("Keine Datensätze mit genau 5000 Zeilen für Meta‑Modell gefunden.")
        return None

    # 2) Innerer Merge aller Meta‑Frames
    df_meta = meta_frames[0]
    for mf in meta_frames[1:]:
        df_meta = pd.merge(df_meta, mf, on=['surrogate_id', 'preis'], how='inner')

    print("\n🔍 Verfügbare Spalten im finalen Meta-Frame (5000er Dateien):")
    for col in df_meta.columns:
        if col not in ['surrogate_id', 'preis']:
            print(" -", col)


    # 3) Nur die explizit gewählten Features verwenden
    available_features = [c for c in df_meta.columns if c not in ['surrogate_id', 'preis']]
    used_features = [f for f in selected_features if f in available_features]
    if not used_features:
        print("Keine der ausgewählten Features vorhanden.")
        return None

    X = df_meta[used_features].values
    y = df_meta['preis'].values

    # 4) Nested CV RidgeCV
    outer_cv = KFold(n_splits=5, shuffle=True, random_state=42)
    alphas = [0.01, 0.1, 1.0, 10.0, 100.0]
    mses, best_model = [], None
    for train_idx, test_idx in outer_cv.split(X):
        X_tr, X_te = X[train_idx], X[test_idx]
        y_tr, y_te = y[train_idx], y[test_idx]
        ridge = RidgeCV(alphas=alphas, cv=5, scoring='neg_mean_squared_error')
        ridge.fit(X_tr, y_tr)
        y_pred = ridge.predict(X_te)
        mses.append(mean_squared_error(y_te, y_pred))
        best_model = ridge

    print(f"Meta‑Modell CV MSE: {np.mean(mses):.2f} ± {np.std(mses):.2f}")

    # 5) Gewichte & Selektion
    weights = dict(zip(used_features, best_model.coef_))
    abs_sum = sum(abs(w) for w in weights.values())
    rel_importances = {f: abs(w)/abs_sum for f, w in weights.items()}
    selected = [f for f, rel in rel_importances.items() if rel >= weight_threshold]

    print(f"Ausgewählte Features (>= {weight_threshold:.0%}):")
    for f in selected:
        print(f"  {f}: Gewicht={weights[f]:.3f}, Anteil={rel_importances[f]:.2%}")

    # 6) Meta‑Vorhersagen auf gesamter Datenmenge
    y_full_pred = best_model.predict(X)
    df_meta_results = pd.DataFrame({
        'surrogate_id': df_meta['surrogate_id'],
        'meta_model': y_full_pred
    })

    # 7) Metriken speichern
    errors = y_full_pred - y
    mse_meta = mean_squared_error(y, y_full_pred)
    rmse_meta = np.sqrt(mse_meta)

    meta_metrics = pd.DataFrame([{
        'Prompt': 'meta_model',
        'R2': r2_score(y, y_full_pred),
        'MAE': mean_absolute_error(y, y_full_pred),
        'MSE': mse_meta,
        'RMSE': rmse_meta,
        'MAPE': np.mean(np.abs(errors / y)) * 100,
        'Std_Error': np.std(errors)
    }]).round(2)

    os.makedirs(config.META_MODEL_OUTPUT, exist_ok=True)
    meta_path = os.path.join(config.META_MODEL_OUTPUT, f"{config.METRIC_PREFIX}meta_model.csv")
    meta_metrics.to_csv(meta_path, index=False)
    print(f"Meta‑Modell Metriken gespeichert unter: {meta_path}")

    # 8) Feature‑Gewichte speichern
    df_weights = pd.DataFrame([
        {'Feature': f, 'Weight': round(weights[f], 3), 'Rel_Importance': round(rel_importances[f], 3)}
        for f in weights
    ])
    df_weights.to_csv(
        os.path.join(config.META_MODEL_OUTPUT, f"{config.METRIC_PREFIX}meta_model_weights.csv"),
        index=False
    )

    # 9) Kategorie-Plots erzeugen
    df_immo = pd.read_csv(config.IN_IMMO_PATH)
    meta_csv = f"{config.METRIC_PREFIX}meta_model.csv"
    compute_metrics_by_category(
        df_meta_results,
        df_immo,
        os.path.join(config.META_MODEL_OUTPUT, meta_csv),
        categories=config.CATEGORY_COLUMNS,
        metric_name=config.DEFAULT_METRIC
    )

    return {f: weights[f] for f in selected}


def build_error_overview(
    result_root: str,
    in_immo_path: str,
    out_dir: str,
    top_n: int = 50,
    criterion: str = "mean_abs"
):
    """
    Erzeugt eine Excel-Datei mit den Top-N surrogate_id nach
    durchschnittlichem absoluten Fehler.
    Enthält:
     - surrogate_id
     - preis
     - zimmeranzahl, fläche, typologie_9, kanton
     - err_<Modell> (signierter Fehler für jedes Modell)
    """
    import glob
    import os
    import pandas as pd
    import numpy as np

    # 1) True-Werte + Metadaten einlesen
    df_immo = pd.read_csv(in_immo_path)[
        ["surrogate_id", "preis", "zimmeranzahl", "fläche", "typologie_9", "kanton"]
    ]

    # 2) Alle Result-CSVs einlesen und Vorhersagespalten umbenennen
    dfs = []
    for file_path in glob.glob(os.path.join(result_root, "**", "*.csv"), recursive=True):
        basename = os.path.splitext(os.path.basename(file_path))[0]
        folder = os.path.basename(os.path.dirname(file_path))
        df = pd.read_csv(file_path)
        pred_cols = [c for c in df.columns if c != "surrogate_id"]
        rename_map = {c: f"{basename}_{folder}_{c}" for c in pred_cols}
        df = df.rename(columns=rename_map)
        dfs.append(df)

    # 3) Zusammenführen aller Vorhersagen auf surrogate_id
    df_all = dfs[0]
    for df in dfs[1:]:
        df_all = pd.merge(df_all, df, on="surrogate_id", how="inner")

    # 4) True-Preis + Metadaten anhängen
    df_all = pd.merge(df_all, df_immo, on="surrogate_id", how="left")

    # 5) Alle relevanten Spalten auf numerisch zwingen (Strings → NaN)
    df_all['preis'] = pd.to_numeric(df_all['preis'], errors='coerce')
    model_cols = [
        c for c in df_all.columns
        if c not in ["surrogate_id", "preis", "zimmeranzahl", "fläche", "typologie_9", "kanton"]
    ]
    df_all[model_cols] = df_all[model_cols].apply(pd.to_numeric, errors='coerce')

    # 6) Fehler-Spalten anlegen (signiert)
    for col in model_cols:
        df_all[f"err_{col}"] = df_all[col] - df_all["preis"]
    err_cols = [f"err_{c}" for c in model_cols]

    # 7) Auswahlkriterium berechnen (nur mean_abs)
    if criterion == "mean_abs":
        df_all["score"] = df_all[err_cols].abs().mean(axis=1)
    else:
        raise ValueError("Nur 'mean_abs' als Kriterium unterstützt.")

    # 8) Top N auswählen
    df_top = df_all.sort_values("score", ascending=False).head(top_n)

    # 9) Spalten für Ausgabe: ID, Preis, Metadaten + Fehler-Spalten
    cols_to_save = [
        "surrogate_id", "preis", "zimmeranzahl", "fläche", "typologie_9", "kanton"
    ] + err_cols
    df_top = df_top[cols_to_save]

    # 10) Als Excel speichern
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"top{top_n}_fehleruebersicht.xlsx")
    df_top.to_excel(out_path, index=False)
    print(f"[build_error_overview] Excel gespeichert unter: {out_path}")

def plot_wohnungsanzahl_pro_kanton(df_immo: pd.DataFrame):
    """
    Zeigt eine Choroplethenkarte der Schweiz, wobei die Farbintensität
    der Anzahl der Wohnungen pro Kanton entspricht.
    """
    import matplotlib.pyplot as plt
    import geopandas as gpd

    # Anzahl Wohnungen pro Kanton berechnen
    canton_counts = df_immo['kanton'].value_counts().reset_index()
    canton_counts.columns = ['kanton', 'anzahl_wohnungen']

    # Shapefile laden
    gdf = gpd.read_file(config.CANTON_SHAPEFILE)

    # Kanton-Namen zu Kürzeln mappen (wie in deinen bisherigen Plots)
    mapping = {
        'Zürich': 'zh', 'Bern': 'be', 'Luzern': 'lu', 'Uri': 'ur', 'Schwyz': 'sz',
        'Obwalden': 'ow', 'Nidwalden': 'nw', 'Glarus': 'gl', 'Zug': 'zg',
        'Fribourg': 'fr', 'Solothurn': 'so', 'Basel-Stadt': 'bs', 'Basel-Landschaft': 'bl',
        'Schaffhausen': 'sh', 'Appenzell Ausserrhoden': 'ar', 'Appenzell Innerrhoden': 'ai',
        'St. Gallen': 'sg', 'Graubünden': 'gr', 'Aargau': 'ag', 'Thurgau': 'tg',
        'Ticino': 'ti', 'Vaud': 'vd', 'Valais': 'vs', 'Neuchâtel': 'ne',
        'Genève': 'ge', 'Jura': 'ju'
    }
    gdf['kantonskuerzel'] = gdf['NAME'].map(mapping)

    # Mergen: Anzahl Wohnungen pro Kanton
    merged = gdf.merge(canton_counts, left_on='kantonskuerzel', right_on='kanton', how='left')

    # Plot
    fig, ax = plt.subplots(figsize=(8, 6))
    merged.plot(
        column='anzahl_wohnungen',
        ax=ax,
        cmap='Blues',
        edgecolor='white',
        linewidth=0.5,
        legend=True,
        legend_kwds={'label': "Anzahl Wohnungen", 'shrink': 0.6},
        missing_kwds={'color': 'lightgrey'}
    )
    ax.axis('off')
    plt.tight_layout()
    plt.show()

def main():
    os.makedirs(config.META_MODEL_OUTPUT, exist_ok=True)
    df_immo = pd.read_csv(config.IN_IMMO_PATH)
    df_immo_subset = df_immo[['surrogate_id', 'preis']]
    pattern = os.path.join(config.RESULTS_ROOT, '**', '*.csv')
    all_files = glob.glob(pattern, recursive=True)
    # Alle Dateien, deren Dateiname mit einem der Prefixe in EXCLUDE_PREFIXES beginnt, entfernen
    result_files = [
        f for f in all_files
        if not any(os.path.basename(f).startswith(prefix) for prefix in config.EXCLUDE_PREFIXES)
    ]

    if not result_files:
        print(f"Keine CSV-Dateien im Verzeichnis '{config.RESULTS_ROOT}' gefunden.")
        return

    # Einzel-Metriken pro Datei und Kategorie-Plot
    for file_path in result_files:
        print(f"Verarbeite Datei: {file_path}")
        df_results = pd.read_csv(file_path)
        df_metrics, used_count = compute_metrics(df_results, df_immo_subset)
        print(f"Anzahl der verwendeten Datensätze für '{os.path.basename(file_path)}': {used_count}")
        # 1) Relativen Pfad unter RESULTS_ROOT ermitteln
        dir_name = os.path.dirname(file_path)
        rel_dir = os.path.relpath(dir_name, config.RESULTS_ROOT)

        # 2) Ausgabeordner unter RESULTS_OUTPUT_ROOT anlegen
        out_dir = os.path.join(config.RESULTS_OUTPUT_ROOT, rel_dir)
        os.makedirs(out_dir, exist_ok=True)
 
        # 3) Metriken‐Datei speichern
        base_name = os.path.basename(file_path)
        output_name = config.METRIC_PREFIX + base_name
        output_path = os.path.join(out_dir, output_name)
        df_metrics.to_csv(output_path, index=False)
        print(f"Metriken gespeichert unter: {output_path}\n")

        # 4) Plots ebenfalls im neuen out_dir anlegen
        compute_metrics_by_category(
            df_results,
            df_immo,
            os.path.join(out_dir, base_name),
            categories=config.CATEGORY_COLUMNS,
            metric_name=config.DEFAULT_METRIC
        )

    # Fehlertabelle für die 50 IDs mit dem höchsten mittleren Fehler
    build_error_overview(
        result_root = config.RESULTS_ROOT,
        in_immo_path = config.IN_IMMO_PATH,
        out_dir      = os.path.join(config.RESULTS_OUTPUT_ROOT, "fehleranalyse"),
        top_n        = 50,
        criterion    = "mean_abs"
    )

    # Meta-Modell-Funktion aufrufen
    selected_features = [
    'xgboost_prediction_abc_meta',
    'faiss_k10_weighted_mean',
    'gpt-4o-mini_mean_meta',
    'gpt-4o-mini_response_distanz',
    ]

    compute_meta_model(
        result_files=result_files,
        df_immo_subset=df_immo[['surrogate_id', 'preis']],
        selected_features=selected_features,
        weight_threshold=0.01
    )

    # Anzahl Wohunugen pro Kanton
    plot_wohnungsanzahl_pro_kanton(df_immo)



if __name__ == "__main__":
    main()
