import os
import json
import pandas as pd
import numpy as np
import xgboost as xgb
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import config

# Funktion zum Laden des trainierten Modells und Vorhersagen generieren
def lade_modell_und_predict(model_label, feature_categories, test_data, meta):
    print(f"\n== Vorhersage mit Modell {model_label} ==")

    # Featureliste generieren
    features = []
    for category in feature_categories:
        features.extend([var for var in meta[category].keys() if var not in config.EXCLUDE_FEATURES])

    # Pfade
    model_folder = os.path.join(config.MODEL_OUTPUT_DIR, model_label)
    model_path = os.path.join(model_folder, "model_5000_all.xgb")

    # Modell laden
    model = xgb.XGBRegressor()
    model.load_model(model_path)

    # Testdaten vorbereiten
    X_test_orig = test_data[features]
    X_test = pd.get_dummies(X_test_orig)

    # Feature-Matching sicherstellen (wie im Training)
    with open(os.path.join(model_folder, f"hyperparams_{model_label}.json"), encoding=config.JSON_ENCODING) as f:
        hyperparams = json.load(f)

    # Dummy-Spalten nach Trainingsfeatures angleichen
    training_columns = model.get_booster().feature_names
    for col in training_columns:
        if col not in X_test.columns:
            X_test[col] = 0
    X_test = X_test[training_columns]

    # Vorhersagen
    y_pred = model.predict(X_test)
    return pd.Series(np.round(y_pred, 0).astype(int), index=test_data.index)

# Hauptteil
if __name__ == "__main__":
    # Daten einlesen
    data = pd.read_csv(config.CSV_PATH, encoding=config.CSV_ENCODING)
    with open(config.JSON_PATH, 'r', encoding=config.JSON_ENCODING) as f:
        meta = json.load(f)

    # Testdaten basierend auf split_1000
    test_data = data[data["split_5000"] == "test"]

    # Modelle definieren
    models_to_use = {
        "A": config.A,
        "B": config.B,
        "C": config.C
    }

    # Vorhersagen erzeugen
    predictions = {}
    for model_label, feature_categories in models_to_use.items():
        predictions[model_label] = lade_modell_und_predict(model_label, feature_categories, test_data, meta)

    # Zusammenführen
    result_df = test_data[['surrogate_id']].copy()
    result_df['prediction_a'] = predictions["A"]
    result_df['prediction_ab'] = predictions["B"]
    result_df['prediction_abc'] = predictions["C"]

    # Speichern
    result_df.to_csv(config.RESULT_OUTPUT_PATH_5000_ALL, index=False, encoding=config.CSV_ENCODING)
    print("Vorhersagen erfolgreich gespeichert unter:", config.RESULT_OUTPUT_PATH_5000_ALL)
