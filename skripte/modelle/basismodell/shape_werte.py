import os
import json
import numpy as np
import pandas as pd
import xgboost as xgb
import shap

import config

# ----------------------------------------------------------------------------
# Hilfsfunktionen
# ----------------------------------------------------------------------------

def get_feature_list(meta, categories):
    features = []
    for category in categories:
        features.extend([var for var in meta[category].keys() if var not in config.EXCLUDE_FEATURES])
    return features

def prepare_X(data, feature_list):
    X = data[feature_list]
    X_enc = pd.get_dummies(X)
    return X_enc, X

# ----------------------------------------------------------------------------
# Hauptskript
# ----------------------------------------------------------------------------

if __name__ == "__main__":
    # 1. Daten und Metadaten einlesen
    data = pd.read_csv(config.CSV_PATH, encoding=config.CSV_ENCODING)
    with open(config.JSON_PATH, 'r', encoding=config.JSON_ENCODING) as f:
        meta = json.load(f)

    # 2. Trainings‐ und Testsplit
    train = data[data["split_1000"] == "train"]
    #test  = data[data["split_1000"] == "test"]   # falls später nötig

    # 3. Für jedes Modell: SHAP‐Werte berechnen & speichern
    for model_label, feature_cats in {"A": config.A, "B": config.B, "C": config.C}.items():
        print(f"\n== Modell {model_label} ==")

        # 3.1 geladenes Modell
        model_dir = os.path.join(config.MODEL_OUTPUT_DIR, model_label)
        model_path = os.path.join(model_dir, "model.xgb")
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Modell nicht gefunden: {model_path}")
        model = xgb.XGBRegressor()
        model.load_model(model_path)

        # 3.2 Feature‐Listen und One‐Hot‐Encoding
        features = get_feature_list(meta, feature_cats)
        X_train_enc, X_train_orig = prepare_X(train, features)
        # Spalten‐Alignment: nur nötig, wenn man Testdaten rechnet

        # 3.3 SHAP‐Explainer und Werte
        explainer = shap.TreeExplainer(model)
        shap_values = explainer.shap_values(X_train_enc)

        # 3.4 SHAP‐Werte als NumPy‐Array speichern
        shap_values_path = os.path.join(model_dir, f"shap_values_{model_label}.npy")
        np.save(shap_values_path, shap_values)
        print(f"SHAP‐Array gespeichert in: {shap_values_path}")

        # 3.5 Aggregierte SHAP pro Original‐Feature
        abs_means = np.abs(shap_values).mean(axis=0)  # mean(|SHAP|)
        dummy_map = dict(zip(X_train_enc.columns, abs_means))

        # Kategoriespalten erkennen
        cat_cols = X_train_orig.select_dtypes(include=['object']).columns.tolist()
        agg_shap = {}
        for feat in features:
            if feat in cat_cols:
                dummies = [c for c in X_train_enc.columns if c.startswith(feat + "_")]
                if dummies:
                    agg_shap[feat] = float(sum(dummy_map[d] for d in dummies))
                else:
                    agg_shap[feat] = float(dummy_map.get(feat, 0.0))
            else:
                agg_shap[feat] = float(dummy_map.get(feat, 0.0))

        # 3.6 Aggregierte Werte als JSON speichern
        agg_path = os.path.join(model_dir, f"aggregated_shap_{model_label}.json")
        with open(agg_path, "w", encoding=config.JSON_ENCODING) as fout:
            json.dump(agg_shap, fout, indent=4, ensure_ascii=False)
        print(f"Aggregierte SHAP‐Werte gespeichert in: {agg_path}")
