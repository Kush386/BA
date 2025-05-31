import os
import json
import numpy as np
import pandas as pd
import xgboost as xgb
import matplotlib.pyplot as plt
import shap
import optuna

from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, cross_val_score

import config

# ============================================================================
# Hilfsfunktionen
# ============================================================================

def get_feature_list(meta, categories):
    """
    Erzeugt eine Liste von Features basierend auf den übergebenen Kategorien.
    Ausschluss: Features, die in config.EXCLUDE_FEATURES stehen.
    """
    features = []
    for category in categories:
        features.extend([var for var in meta[category].keys() if var not in config.EXCLUDE_FEATURES])
    return features

def prepare_data(data, feature_list):
    """
    Extrahiert die Spalten aus dem DataFrame und wendet One-Hot-Encoding
    auf kategoriale Features an. Dabei wird sichergestellt, dass Trainings- und Testdaten
    dieselben Spalten haben.
    """
    X = data[feature_list]
    X_enc = pd.get_dummies(X)
    return X_enc

def objective(trial, X, y):
    """
    Optuna-Objective-Funktion: 
    - Definiert den Hyperparameter-Raum
    - Führt eine KFold-Cross-Validation durch
    - Liefert den durchschnittlichen MSE als Optimierungskriterium
    """
    param = {
        "n_estimators": trial.suggest_int("n_estimators", 800, 1200, step=100),
        "max_depth": trial.suggest_int("max_depth", 7, 10),
        "learning_rate": trial.suggest_float("learning_rate", 1e-3, 0.3, log=True),
        "subsample": trial.suggest_float("subsample", 0.7, 1.0, step=0.1),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.7, 1.0, step=0.1),
        "reg_alpha": trial.suggest_float("reg_alpha", 1e-8, 10.0, log=True),
        "reg_lambda": trial.suggest_float("reg_lambda", 1e-8, 10.0, log=True),
        "tree_method": "hist",
        "random_state": 42
    }
    model = xgb.XGBRegressor(**param)
    cv = KFold(n_splits=3, shuffle=True, random_state=42)
    scores = cross_val_score(model, X, y, cv=cv, scoring="neg_mean_squared_error")
    mse = -scores.mean()
    return mse

def train_and_evaluate_model(model_label, feature_categories, train_data, test_data, meta):
    """
    Trainiert ein XGBoost-Modell für das gegebene Feature-Set.
    - Berechnet und optimiert Hyperparameter mittels Optuna mit nested CV
    - Trainiert das finale Modell mit den optimierten Hyperparametern
    - Berechnet SHAP-Werte und speichert einen Plot
    - Speichert das Modell und die Hyperparameter in einem entsprechenden Ordner
    - Gibt die Testvorhersagen zurück
    """
    print(f"\n==== Training Modell {model_label} ====")
    
    # Erzeuge Features-Liste basierend auf den übergebenen Kategorien
    features = get_feature_list(meta, feature_categories)
    print(f"Verwendete Feature-Spalten für Modell {model_label}:", features)
    
    # Aufteilen in Training und Testdaten (aus gegebenem DataFrame)
    X_train_orig = train_data[features]
    y_train = train_data["preis"]
    
    X_test_orig = test_data[features]
    y_test = test_data["preis"]
    
    # One-Hot-Encoding
    X_train = pd.get_dummies(X_train_orig)
    X_test = pd.get_dummies(X_test_orig)
    X_test = X_test.reindex(columns=X_train.columns, fill_value=0)
    
    # --- Nested Cross-Validation ---
    # Äußerer CV-Loop definieren (z.B. 5-fach)
    outer_cv = KFold(n_splits=5, shuffle=True, random_state=42)
    outer_scores = []

    for train_idx, val_idx in outer_cv.split(X_train):
        # Aufteilen in äußeren Trainings- und Validierungssplit
        X_outer_train = X_train.iloc[train_idx]
        y_outer_train = y_train.iloc[train_idx]
        X_outer_val = X_train.iloc[val_idx]
        y_outer_val = y_train.iloc[val_idx]
        
        # Innerer CV: Hyperparameter-Tuning mittels Optuna für den aktuellen äußeren Fold
        inner_study = optuna.create_study(direction="minimize")
        inner_study.optimize(lambda trial: objective(trial, X_outer_train, y_outer_train), n_trials=config.OPTUNA_TRIALS)
        best_params_inner = inner_study.best_trial.params
        best_params_inner["tree_method"] = "hist"
        best_params_inner["random_state"] = 42
        
        # Modell-Trainierung mit den im inneren CV optimierten Hyperparametern
        model_inner = xgb.XGBRegressor(**best_params_inner)
        model_inner.fit(X_outer_train, y_outer_train)
        y_val_pred = model_inner.predict(X_outer_val)
        
        # MSE des aktuellen äußeren Folds berechnen und sammeln
        score = mean_squared_error(y_outer_val, y_val_pred)
        outer_scores.append(score)

    avg_outer_score = np.mean(outer_scores)
    print(f"Nested CV - Durchschnittlicher outer MSE: {avg_outer_score}")

    # Finaler Trainingsschritt: Optuna-Optimierung über alle Trainingsdaten
    final_study = optuna.create_study(direction="minimize")
    final_study.optimize(lambda trial: objective(trial, X_train, y_train), n_trials=config.OPTUNA_TRIALS)
    best_params_final = final_study.best_trial.params
    best_params_final["tree_method"] = "hist"
    best_params_final["random_state"] = 42

    # Trainiere das finale Modell mit den optimierten Hyperparametern auf allen Trainingsdaten.
    # Die Variable "model" wird verwendet, damit der restliche Code unverändert weiterarbeiten kann.
    model = xgb.XGBRegressor(**best_params_final)
    model.fit(X_train, y_train)

    # Berechne Vorhersagen (Testdaten)
    y_test_pred = model.predict(X_test)
    
    # Berechne und zeige Evaluationsmetriken
    test_mae = mean_absolute_error(y_test, y_test_pred)
    test_mse = mean_squared_error(y_test, y_test_pred)
    test_r2 = r2_score(y_test, y_test_pred)
    test_mape = np.mean(np.abs((y_test - y_test_pred) / y_test)) * 100
    test_std = np.std(y_test - y_test_pred)
    
    print(f"Evaluationsmetriken für Modell {model_label} (Testdaten):")
    print("Mean Absolute Error (MAE):", test_mae)
    print("Mean Squared Error (MSE):", test_mse)
    print("R2-Score:", test_r2)
    print("Mean Absolute Percentage Error (MAPE):", test_mape)
    print("Standardabweichung der Fehler:", test_std)
    
    # Erstelle Ausgabeverzeichnis falls nicht vorhanden
    model_folder = os.path.join(config.MODEL_OUTPUT_DIR, model_label)
    os.makedirs(model_folder, exist_ok=True)
    
    # Speichern des Modells
    model_path = os.path.join(model_folder, "model_5000_all.xgb")
    model.save_model(model_path)
    print(f"Modell {model_label} gespeichert in: {model_path}")
    
    # Speichern der Hyperparameter (verwende best_params_final statt best_params)
    hyperparams_path = os.path.join(model_folder, f"hyperparams_{model_label}_5000_all.json")
    with open(hyperparams_path, "w", encoding=config.JSON_ENCODING) as f:
        json.dump(best_params_final, f, indent=4, ensure_ascii=False)
    print(f"Hyperparameter für Modell {model_label} gespeichert in: {hyperparams_path}")
    """
    # Berechnung der SHAP-Werte (auf den Trainingsdaten)
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_train)
    
    # Aggregiere SHAP-Werte
    categorical_cols = X_train_orig.select_dtypes(include=['object']).columns.tolist()
    dummy_shap_dict = dict(zip(X_train.columns, np.abs(shap_values).mean(axis=0)))
    aggregated_shap = {}
    for feature in features:
        if feature in categorical_cols:
            # Falls Dummy-Spalten vorhanden sind
            relevant_dummies = [col for col in X_train.columns if col.startswith(feature + '_')]
            if relevant_dummies:
                aggregated_shap[feature] = sum(dummy_shap_dict.get(col, 0) for col in relevant_dummies)
            elif feature in dummy_shap_dict:
                aggregated_shap[feature] = dummy_shap_dict[feature]
        else:
            if feature in dummy_shap_dict:
                aggregated_shap[feature] = dummy_shap_dict[feature]
    
    # SHAP-Plot erzeugen und speichern
    features_sorted = sorted(aggregated_shap.items(), key=lambda x: x[1])
    feature_names = [item[0] for item in features_sorted]
    shap_scores = [item[1] for item in features_sorted]
    
    plt.figure(figsize=(10, 6))
    plt.barh(feature_names, shap_scores)
    plt.xlabel("Aggregierter Mean(|SHAP|)")
    plt.title(f"Aggregierter Einfluss pro Originalfeature - Modell {model_label}")
    plt.tight_layout()
    shap_plot_path = os.path.join(model_folder, f"shap_plot_{model_label}.png")
    plt.savefig(shap_plot_path)
    plt.close()
    print(f"SHAP-Plot für Modell {model_label} gespeichert in: {shap_plot_path}")
    """
    return pd.Series(np.round(y_test_pred, 0).astype(int), index=test_data.index)

# ============================================================================
# Hauptteil: Dateneinlesen und Training der Modelle A, B und C in einem Loop
# ============================================================================

# 1. Daten einlesen
data = pd.read_csv(config.CSV_PATH, encoding=config.CSV_ENCODING)
with open(config.JSON_PATH, 'r', encoding=config.JSON_ENCODING) as f:
    meta = json.load(f)

# 2. Aufteilen in Training und Test (basierend auf der Spalte 'split_1000')
train_data = data[data["split_5000"] == "train"]
test_data = data[data["split_5000"] == "test"]

# 3. Definiere, welche Modelle trainiert werden sollen sowie deren Feature-Kategorien:
models_to_train = {
    "A": config.A,
    "B": config.B,
    "C": config.C
}

# Ergebnisse sammeln (Testvorhersagen für jedes Modell)
predictions = {}

for model_label, feature_categories in models_to_train.items():
    predictions[model_label] = train_and_evaluate_model(model_label, feature_categories, train_data, test_data, meta)

# 4. Ergebnisse zusammenführen und im finalen CSV-Format speichern
# Die finale CSV soll folgendes Format haben:
# surrogate_id, prediction_a, prediction_b, prediction_c
# Kopiere test_data mit den relevanten Spalten und behalte den Originalindex
result_df = test_data[['surrogate_id']].copy()

# Füge die Vorhersagen hinzu – da der Index nun identisch ist, ist kein Reindexing notwendig
result_df['prediction_a'] = predictions["A"]
result_df['prediction_ab'] = predictions["B"]
result_df['prediction_abc'] = predictions["C"]

# Speichern des Ergebnis-DataFrames
result_df.to_csv(config.RESULT_OUTPUT_PATH_5000_ALL, index=False, encoding=config.CSV_ENCODING)
print("Die finalen Vorhersagen wurden gespeichert in:", config.RESULT_OUTPUT_PATH_5000_ALL)
"""
# 5. Zusätzliche Meta-Daten der verwendeten Variablen (basierend auf aggregierten SHAP-Werten)
aggregated_shap_final = {}
# Wir aggregieren über alle Kategorien aus der vollständigen FEATURE_CATEGORIES-Liste
for category in config.FEATURE_CATEGORIES:
    for var in meta[category].keys():
        if var not in config.EXCLUDE_FEATURES:
            aggregated_shap_final[var] = True  # Hier kannst du bei Bedarf den SHAP-Wert ergänzen

meta_used = {}
for category, variables in meta.items():
    meta_used[category] = {}
    for var, beschreibung in variables.items():
        if var in aggregated_shap_final:  # Variable wurde verwendet
            meta_used[category][var] = beschreibung

with open(config.JSON_OUTPUT_PATH, 'w', encoding=config.JSON_ENCODING) as f:
    json.dump(meta_used, f, indent=4, ensure_ascii=False)
print("Die Meta-Daten der verwendeten Variablen wurden gespeichert in:", config.JSON_OUTPUT_PATH)
"""