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
    Berechnet für jede Vorherspalgespalte die gängigen Metriken gegen den echten Preis.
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
        errors = df_joined[col] - df_joined['preis']
        metrics_data.append({
            'Prompt': col,
            'R2': r2_score(df_joined['preis'], df_joined[col]),
            'MAE': mean_absolute_error(df_joined['preis'], df_joined[col]),
            'MSE': mean_squared_error(df_joined['preis'], df_joined[col]),
            'MAPE': np.mean(np.abs(errors / df_joined['preis'])) * 100,
            'Std_Error': np.std(errors)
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
    base_without_prefix = base_name.replace(config.FILE_PREFIX, "").replace(".csv", "")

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
                errs = grp[prompt] - grp['preis']
                if metric_name == 'MAPE':
                    val = np.mean(np.abs(errs / grp['preis'])) * 100
                elif metric_name == 'MAE':
                    val = mean_absolute_error(grp['preis'], grp[prompt])
                elif metric_name == 'MSE':
                    val = mean_squared_error(grp['preis'], grp[prompt])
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


def compute_meta_model(result_files, df_immo_subset, weight_threshold: float = 0.1):
    """
    Trainiert ein Meta‑Modell (nested CV Ridge) auf Basis aller Modelle mit exakt 1000 Datensätzen.
    Speichert Meta‑Metriken, Feature‑Gewichte und Kategorie‑Plots im META_MODEL_OUTPUT‑Ordner.
    Berücksichtigt am Ende nur die Modelle, deren Anteil an der Summe der absoluten Gewichte
    mindestens `weight_threshold` beträgt.
    """
    # 1) Alle Kandidaten‑DataFrames sammeln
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
        print("Keine Datensätze mit genau 1000 Zeilen für Meta‑Modell gefunden.")
        return None

    # 2) Innerer Merge aller Meta‑Frames
    df_meta = meta_frames[0]
    for mf in meta_frames[1:]:
        df_meta = pd.merge(df_meta, mf, on=['surrogate_id', 'preis'], how='inner')

    feature_names = [c for c in df_meta.columns if c not in ['surrogate_id', 'preis']]
    X = df_meta[feature_names].values
    y = df_meta['preis'].values

    # 3) Nested CV RidgeCV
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

    # 4) Gewichte & Selektion
    weights = dict(zip(feature_names, best_model.coef_))
    abs_sum = sum(abs(w) for w in weights.values())
    rel_importances = {f: abs(w)/abs_sum for f, w in weights.items()}
    selected = [f for f, rel in rel_importances.items() if rel >= weight_threshold]

    print(f"Ausgewählte Features (>= {weight_threshold:.0%}):")
    for f in selected:
        print(f"  {f}: Gewicht={weights[f]:.3f}, Anteil={rel_importances[f]:.2%}")

    # 5) Meta‑Vorhersagen auf gesamter Datenmenge
    y_full_pred = best_model.predict(X)
    df_meta_results = pd.DataFrame({
        'surrogate_id': df_meta['surrogate_id'],
        'meta_model': y_full_pred
    })

    # 6) Metriken speichern
    errors = y_full_pred - y
    meta_metrics = pd.DataFrame([{
        'Prompt': 'meta_model',
        'R2': r2_score(y, y_full_pred),
        'MAE': mean_absolute_error(y, y_full_pred),
        'MSE': mean_squared_error(y, y_full_pred),
        'MAPE': np.mean(np.abs(errors / y)) * 100,
        'Std_Error': np.std(errors)
    }]).round(2)

    os.makedirs(config.META_MODEL_OUTPUT, exist_ok=True)
    meta_path = os.path.join(config.META_MODEL_OUTPUT, f"{config.METRIC_PREFIX}meta_model.csv")
    meta_metrics.to_csv(meta_path, index=False)
    print(f"Meta‑Modell Metriken gespeichert unter: {meta_path}")

    # 7) Feature‑Gewichte speichern
    df_weights = pd.DataFrame([
        {'Feature': f, 'Weight': round(weights[f],3), 'Rel_Importance': round(rel_importances[f],3)}
        for f in weights
    ])
    df_weights.to_csv(
        os.path.join(config.META_MODEL_OUTPUT, f"{config.METRIC_PREFIX}meta_model_weights.csv"),
        index=False
    )

    # 8) Plots fürs Meta‑Modell nach Kategorien
    #   Wir benötigen das volle Immobilien‑DataFrame:
    df_immo = pd.read_csv(config.IN_IMMO_PATH)
    compute_metrics_by_category(
        df_meta_results,
        df_immo,
        os.path.join(config.META_MODEL_OUTPUT, f"{config.FILE_PREFIX}meta_model.csv"),
        categories=config.CATEGORY_COLUMNS,
        metric_name=config.DEFAULT_METRIC
    )

    return {f: weights[f] for f in selected}



def main():
    df_immo = pd.read_csv(config.IN_IMMO_PATH)
    df_immo_subset = df_immo[['surrogate_id', 'preis']]
    pattern = os.path.join(config.RESULTS_ROOT, '**', f"{config.FILE_PREFIX}*.csv")
    result_files = glob.glob(pattern, recursive=True)

    if not result_files:
        print(f"Keine Dateien mit Prefix '{config.FILE_PREFIX}' in '{config.RESULTS_ROOT}' gefunden.")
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
        output_name = base_name.replace(config.FILE_PREFIX, config.METRIC_PREFIX, 1)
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

    # Meta-Modell-Funktion aufrufen
    compute_meta_model(result_files, df_immo_subset)


if __name__ == "__main__":
    main()
