# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np
import json
import matplotlib.pyplot as plt
import optuna
from BorutaShap import BorutaShap
import shap
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import cross_val_score, KFold
from xgboost import XGBRegressor
import config

# ==================================================
# 1. Daten laden und Grund-Setup
# ==================================================

# 1.1 Daten einlesen (mit expliziter Encoding-Angabe)
data = pd.read_csv(config.CSV_PATH, encoding=config.CSV_ENCODING)

# 1.2 Metadaten einlesen
with open(config.JSON_PATH, 'r', encoding=config.JSON_ENCODING) as f:
    meta = json.load(f)

# 1.3 Feature-Auswahl anhand der im config definierten Kategorien
feature_list = []
for category in config.FEATURE_CATEGORIES:
    feature_list.extend([var for var in meta[category].keys() if var not in config.EXCLUDE_FEATURES])

print("Verwendete Feature-Spalten:", feature_list)

# 1.4 Train-/Test-Split (gemäß Spalte 'split_1000')
train_data = data[data["split_1000"] == "train"]
test_data  = data[data["split_1000"] == "test"]

# 1.5 X- und y-Definition
X_train_orig = train_data[feature_list]
y_train = train_data["preis"]

X_test_orig  = test_data[feature_list]
y_test  = test_data["preis"]

# 1.6 Kategoriale Spalten identifizieren (Datentyp object)
categorical_cols = X_train_orig.select_dtypes(include=['object']).columns.tolist()

# 1.7 One-Hot-Encoding
X_train_dummies = pd.get_dummies(X_train_orig)
X_test_dummies  = pd.get_dummies(X_test_orig)
# Auf gleiche Spalten bringen
X_test_dummies = X_test_dummies.reindex(columns=X_train_dummies.columns, fill_value=0)

# ==================================================
# 2. Erste Hyperparameter-Optimierung mit Optuna
#    (auf Basis aller Features)
# ==================================================

# Beispielhafte Parameterräume (XGBoost) – ggf. anpassen!
def objective(trial):
    # Hyperparameter-Suchraum definieren
    param = {
        "n_estimators": trial.suggest_int("n_estimators", 100, 1000, step=100),
        "max_depth": trial.suggest_int("max_depth", 2, 10),
        "learning_rate": trial.suggest_float("learning_rate", 1e-3, 0.3, log=True),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0, step=0.1),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0, step=0.1),
        "reg_alpha": trial.suggest_float("reg_alpha", 1e-8, 10.0, log=True),
        "reg_lambda": trial.suggest_float("reg_lambda", 1e-8, 10.0, log=True),
        "tree_method": "hist",       # schnellere Methode
        "random_state": 42
    }
    
    # Modell definieren
    model = XGBRegressor(**param)
    
    # Cross-Validation (z. B. 3- oder 5-fach)
    cv = KFold(n_splits=3, shuffle=True, random_state=42)
    
    # Negatives MSE zur Minimierung (mean_squared_error) 
    scores = cross_val_score(model, X_train_dummies, y_train, 
                             scoring="neg_mean_squared_error",
                             cv=cv,
                             n_jobs=-1)
    
    # Mittelwert der MSE-Ergebnisse (negatives Vorzeichen beachten)
    avg_mse = -scores.mean()
    return avg_mse

# Studie definieren und laufen lassen
study = optuna.create_study(direction="minimize")
study.optimize(objective, n_trials=30, show_progress_bar=True)  # n_trials = 30 rein exemplarisch

# Bestes Ergebnis
print("\n=== Ergebnis der ersten Optuna-Studie ===")
print("Beste Parameter:", study.best_params)
print("Bestes MSE:", study.best_value)

# 2.1 Finales Modell (1. Durchlauf) mit gefundenen Parametern trainieren
best_params_first_round = study.best_params
model_first = XGBRegressor(**best_params_first_round)
model_first.fit(X_train_dummies, y_train)

# 2.2 Evaluation (erstes Modell)
y_train_pred = model_first.predict(X_train_dummies)
y_test_pred  = model_first.predict(X_test_dummies)

train_mae = mean_absolute_error(y_train, y_train_pred)
train_mse = mean_squared_error(y_train, y_train_pred)
train_r2  = r2_score(y_train, y_train_pred)
train_mape = np.mean(np.abs((y_train - y_train_pred) / y_train)) * 100

test_mae = mean_absolute_error(y_test, y_test_pred)
test_mse = mean_squared_error(y_test, y_test_pred)
test_r2  = r2_score(y_test, y_test_pred)
test_mape = np.mean(np.abs((y_test - y_test_pred) / y_test)) * 100

print("\n=== Evaluationsmetriken (erstes Modell) ===")
print("Train MAE:", train_mae, " | Test MAE:", test_mae)
print("Train MSE:", train_mse, " | Test MSE:", test_mse)
print("Train R2: ", train_r2,  " | Test R2: ", test_r2)
print("Train MAPE:", train_mape, "| Test MAPE:", test_mape)


# ==================================================
# 3. Feature-Selection via BorutaShap
#    (auf Basis des ersten Modells oder ähnlicher Einstellungen)
# ==================================================

# BorutaShap benötigt ein Modell-Objekt. Du kannst hier das erste Modell
# oder ein ähnliches instanziieren (ggf. mit den gefundenen Parametern).
boruta_model = XGBRegressor(**best_params_first_round)

# Initialisierung von BorutaShap
boruta_selector = BorutaShap(
    model=boruta_model,
    importance_measure="shap",  # nutze SHAP
    classification=False
)

print("\nStarte BorutaShap ...")
# Achtung: Je nach Datenmenge kann das sehr lange dauern.
# n_trials steuert die Iterationen, bis ein Feature eindeutig akzeptiert/verworfen wird.
boruta_selector.fit(
    X=X_train_dummies, 
    y=y_train, 
    n_trials=100,           # Anzahl Iterationen (anpassen!)
    sample=False,           # ggf. True, wenn sehr große Daten
    train_or_test="train", 
    verbose=True
)

# Akzeptierte, abgelehnte und noch "tentative" Features
print("\nBorutaShap - akzeptierte Features:", boruta_selector.accepted)
print("BorutaShap - verworfene Features:", boruta_selector.rejected)
print("BorutaShap - Tentative Features:", boruta_selector.tentative)

# Für die "tentative"-Features kann man z. B. eine RoughFix-Strategie anwenden:
# boruta_selector.TentativeRoughFix()
# accepted_after_roughfix = boruta_selector.accepted
# print("Akzeptierte Features nach RoughFix:", accepted_after_roughfix)

# Wir nehmen hier exemplarisch die "accepted" als finale Auswahl
final_features = boruta_selector.accepted

# ==================================================
# 4. Neues Feature-Set erstellen
# ==================================================
X_train_reduced = X_train_dummies[final_features]
X_test_reduced  = X_test_dummies[final_features]

# ==================================================
# 5. Erneute Hyperparameter-Optimierung 
#    auf dem reduzierten Feature-Set
# ==================================================

# Damit die zweite Suche effizienter ist, kannst du die Suchräume ggf. um 
# das Ergebnis der ersten Studie herum einschränken. Hier beispielhaft:
def objective_reduced(trial):
    # Eingrenzung der Parameter um best_params_first_round
    # z. B. Variation +- 20% um die besten Werte, nur als Beispiel:
    best_n_est    = best_params_first_round["n_estimators"]
    best_lr       = best_params_first_round["learning_rate"]
    best_max_depth= best_params_first_round["max_depth"]

    param = {
        "n_estimators": trial.suggest_int("n_estimators", 
                                          max(50, best_n_est - 200), 
                                          best_n_est + 200, step=50),
        "max_depth": trial.suggest_int("max_depth", 
                                       max(2, best_max_depth - 3), 
                                       best_max_depth + 3),
        "learning_rate": trial.suggest_float("learning_rate", 
                                             best_lr/5, 
                                             min(best_lr*5, 0.3),
                                             log=True),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0, step=0.1),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0, step=0.1),
        "reg_alpha": trial.suggest_float("reg_alpha", 1e-8, 10.0, log=True),
        "reg_lambda": trial.suggest_float("reg_lambda", 1e-8, 10.0, log=True),
        "tree_method": "hist",
        "random_state": 42
    }
    
    model = XGBRegressor(**param)
    cv = KFold(n_splits=3, shuffle=True, random_state=42)
    scores = cross_val_score(model, X_train_reduced, y_train, 
                             scoring="neg_mean_squared_error", cv=cv, n_jobs=-1)
    return -scores.mean()

study_reduced = optuna.create_study(direction="minimize")
study_reduced.optimize(objective_reduced, n_trials=30, show_progress_bar=True)

print("\n=== Ergebnis der zweiten Optuna-Studie (reduziertes Feature-Set) ===")
print("Beste Parameter:", study_reduced.best_params)
print("Bestes MSE:", study_reduced.best_value)

best_params_second_round = study_reduced.best_params

# Finales Modell (2. Durchlauf) auf reduzierten Features
model_second = XGBRegressor(**best_params_second_round)
model_second.fit(X_train_reduced, y_train)

# ==================================================
# 6. Finale Evaluation (reduziertes Feature-Set)
# ==================================================
y_train_pred_2 = model_second.predict(X_train_reduced)
y_test_pred_2  = model_second.predict(X_test_reduced)

train_mae_2 = mean_absolute_error(y_train, y_train_pred_2)
train_mse_2 = mean_squared_error(y_train, y_train_pred_2)
train_r2_2  = r2_score(y_train, y_train_pred_2)
train_mape_2 = np.mean(np.abs((y_train - y_train_pred_2) / y_train)) * 100

test_mae_2 = mean_absolute_error(y_test, y_test_pred_2)
test_mse_2 = mean_squared_error(y_test, y_test_pred_2)
test_r2_2  = r2_score(y_test, y_test_pred_2)
test_mape_2 = np.mean(np.abs((y_test - y_test_pred_2) / y_test)) * 100

print("\n=== Evaluationsmetriken (zweites Modell, reduzierte Features) ===")
print("Train MAE:", train_mae_2, " | Test MAE:", test_mae_2)
print("Train MSE:", train_mse_2, " | Test MSE:", test_mse_2)
print("Train R2: ", train_r2_2,  " | Test R2: ", test_r2_2)
print("Train MAPE:", train_mape_2, "| Test MAPE:", test_mape_2)

# ==================================================
# 7. SHAP-Auswertung auf dem finalen Modell
# ==================================================
explainer = shap.TreeExplainer(model_second)
shap_values = explainer.shap_values(X_train_reduced)

# Durchschnittliche absolute SHAP-Werte je Spalte
mean_abs_shap = np.abs(shap_values).mean(axis=0)
dummy_shap_dict = dict(zip(X_train_reduced.columns, mean_abs_shap))

# ==================================================
# 8. Aggregation der SHAP-Werte auf "Original-Features"
#    (falls Dummy-Features zusammengefasst werden sollen)
# ==================================================

# Wir wollen wieder unsere ursprünglichen Feature-Namen heranziehen (feature_list).
# Hierzu mapen wir die Dummy-Spalten, die z. B. "kategorie_xyz" heißen, zurück
# auf das Original "kategorie".
aggregated_shap = {}
for feat in feature_list:
    if feat in categorical_cols:
        # Alle Dummy-Spalten, die mit 'feat_' beginnen
        relevant_dummies = [col for col in X_train_reduced.columns if col.startswith(feat + '_')]
        if relevant_dummies:
            aggregated_shap[feat] = sum(dummy_shap_dict[col] for col in relevant_dummies if col in dummy_shap_dict)
        else:
            # Falls es doch eine direkte Spalte geben sollte
            if feat in dummy_shap_dict:
                aggregated_shap[feat] = dummy_shap_dict[feat]
    else:
        if feat in dummy_shap_dict:
            aggregated_shap[feat] = dummy_shap_dict[feat]

# ==================================================
# 9. Meta-Daten aktualisieren (nur reduzierte Features)
# ==================================================
meta_used = {}
for category, variables in meta.items():
    meta_used[category] = {}
    for var, beschreibung in variables.items():
        if var in aggregated_shap:  # Wenn die Variable (nach Aggregation) genutzt wurde
            meta_used[category][var] = beschreibung

# Speichern der neuen JSON-Datei im gleichen Format
with open(config.JSON_OUTPUT_PATH, 'w', encoding=config.JSON_ENCODING) as f:
    json.dump(meta_used, f, indent=4, ensure_ascii=False)

print("\nDie Meta-Daten der verwendeten Variablen wurden gespeichert in:", config.JSON_OUTPUT_PATH)

# ==================================================
# 10. Visualisierung der aggregierten SHAP-Werte
# ==================================================
features_sorted = sorted(aggregated_shap.items(), key=lambda x: x[1])
feature_names = [item[0] for item in features_sorted]
shap_scores = [item[1] for item in features_sorted]

plt.figure(figsize=(10, 6))
plt.barh(feature_names, shap_scores)
plt.xlabel("Aggregierter Mean(|SHAP|)")
plt.title("Aggregierter Einfluss pro Originalfeature (reduziertes Modell)")
plt.tight_layout()
plt.show()
