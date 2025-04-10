import pandas as pd
import json
import xgboost as xgb
import matplotlib.pyplot as plt
import config
import shap
import numpy as np
import optuna

from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, cross_val_score

# 1. Daten einlesen (mit expliziter Encoding-Angabe)
data = pd.read_csv(config.CSV_PATH, encoding=config.CSV_ENCODING)
with open(config.JSON_PATH, 'r', encoding=config.JSON_ENCODING) as f:
    meta = json.load(f)

# 2. Auswahl der erklärenden Variablen aus den angegebenen Kategorien
feature_list = []
for category in config.FEATURE_CATEGORIES:
    feature_list.extend([var for var in meta[category].keys() if var not in config.EXCLUDE_FEATURES])
print("Verwendete Feature-Spalten:", feature_list)

# 3. Splitte die Daten in Training und Test anhand der Spalte 'split_5000'
train_data = data[data["split_5000"] == "train"]
test_data = data[data["split_5000"] == "test"]

# 4. Erstelle Feature-DataFrames und Zielvariablen für Training und Test
X_train_orig = train_data[feature_list]
y_train = train_data["preis"]

X_test_orig = test_data[feature_list]
y_test = test_data["preis"]

# 5. Identifiziere kategoriale Variablen im Trainingsset (Datentyp 'object')
categorical_cols = X_train_orig.select_dtypes(include=['object']).columns.tolist()

# 6. One-Hot-Encoding: Wandle kategoriale Variablen in Dummy-Spalten um
X_train = pd.get_dummies(X_train_orig)
X_test = pd.get_dummies(X_test_orig)
# Sicherstellen, dass Testdaten dieselben Spalten wie Trainingsdaten haben
X_test = X_test.reindex(columns=X_train.columns, fill_value=0)

# 7. Hyperparameter-Optimierung mittels Optuna
def objective(trial, X, y) -> float:
    # Definition des Hyperparameter-Raums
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
    # Erzeugen des Modells mit den aktuellen Parametern
    model = xgb.XGBRegressor(**param)
    cv = KFold(n_splits=3, shuffle=True, random_state=42)
    # Verwende negative MSE, daher muss der Mittelwert negiert werden
    scores = cross_val_score(model, X, y, cv=cv, scoring="neg_mean_squared_error")
    mse = -scores.mean()
    return mse

# Erstellung und Optimierung der Studie (Anzahl Versuche, anpassbar)
study = optuna.create_study(direction="minimize")
study.optimize(lambda trial: objective(trial, X_train, y_train), n_trials=1)
print("Beste Hyperparameter:", study.best_trial.params)
print("Bester CV-Score (MSE):", study.best_trial.value)

# 8. Finales Training des Modells auf dem gesamten Trainingsset mit den optimierten Hyperparametern
best_params = study.best_trial.params
best_params["tree_method"] = "hist"
best_params["random_state"] = 42

model = xgb.XGBRegressor(**best_params)
model.fit(X_train, y_train)

# 9. Vorhersagen für Trainings- und Testdaten
y_train_pred = model.predict(X_train)
y_test_pred = model.predict(X_test)

# 10. Berechne Evaluationsmetriken für das Trainingsset
train_mae = mean_absolute_error(y_train, y_train_pred)
train_mse = mean_squared_error(y_train, y_train_pred)
train_r2 = r2_score(y_train, y_train_pred)
train_mape = np.mean(np.abs((y_train - y_train_pred) / y_train)) * 100
train_std = np.std(y_train - y_train_pred)

# Berechne Evaluationsmetriken für das Testset
test_mae = mean_absolute_error(y_test, y_test_pred)
test_mse = mean_squared_error(y_test, y_test_pred)
test_r2 = r2_score(y_test, y_test_pred)
test_mape = np.mean(np.abs((y_test - y_test_pred) / y_test)) * 100
test_std = np.std(y_test - y_test_pred)

print("\nEvaluationsmetriken - Trainingsset:")
print("Mean Absolute Error (MAE):", train_mae)
print("Mean Squared Error (MSE):", train_mse)
print("R2-Score:", train_r2)
print("Mean Absolute Percentage Error (MAPE):", train_mape)
print("Standardabweichung der Fehler:", train_std)

print("\nEvaluationsmetriken - Testset:")
print("Mean Absolute Error (MAE):", test_mae)
print("Mean Squared Error (MSE):", test_mse)
print("R2-Score:", test_r2)
print("Mean Absolute Percentage Error (MAPE):", test_mape)
print("Standardabweichung der Fehler:", test_std)

# 11. Die Vorhersage des Modells mit passender 'surrogate_id' abspeichern
# Erstellen eines DataFrames mit 'surrogate_id' aus den ursprünglichen Testdaten
result_df = test_data[['surrogate_id']].copy()
result_df['xgboost'] =  np.round(y_test_pred, 0).astype(int)

# Speichern des DataFrames als CSV
result_df.to_csv(config.RESULT_OUTPUT_PATH, index=False, encoding=config.CSV_ENCODING)
print("Die Vorhersagen wurden gespeichert in:", config.RESULT_OUTPUT_PATH)

# 12. SHAP-Werte berechnen (auf den Trainingsdaten)
explainer = shap.TreeExplainer(model)
shap_values = explainer.shap_values(X_train)

# 13. Berechne den durchschnittlichen absoluten SHAP-Wert für jede Spalte
mean_abs_shap = np.abs(shap_values).mean(axis=0)
dummy_shap_dict = dict(zip(X_train.columns, mean_abs_shap))

# 14. Aggregiere die SHAP-Werte:
#     - Für numerische Features wird der jeweilige SHAP-Wert übernommen.
#     - Für kategoriale Features (in 'categorical_cols') werden die zugehörigen Dummy-Spalten aufsummiert.
aggregated_shap = {}
for feature in feature_list:
    if feature in categorical_cols:
        relevant_dummies = [col for col in X_train.columns if col.startswith(feature + '_')]
        if relevant_dummies:
            aggregated_shap[feature] = sum(dummy_shap_dict[col] for col in relevant_dummies)
        else:
            if feature in dummy_shap_dict:
                aggregated_shap[feature] = dummy_shap_dict[feature]
    else:
        if feature in dummy_shap_dict:
            aggregated_shap[feature] = dummy_shap_dict[feature]

# 15. Erstelle eine neue Meta-Struktur mit den verwendeten Variablen
meta_used = {}
for category, variables in meta.items():
    meta_used[category] = {}
    for var, beschreibung in variables.items():
        if var in aggregated_shap:  # Variable wurde verwendet
            meta_used[category][var] = beschreibung

# Speichern der neuen JSON-Datei im gleichen Format (UTF-8, ohne Escape-Sequenzen)
with open(config.JSON_OUTPUT_PATH, 'w', encoding=config.JSON_ENCODING) as f:
    json.dump(meta_used, f, indent=4, ensure_ascii=False)
print("Die Meta-Daten der verwendeten Variablen wurden gespeichert in:", config.JSON_OUTPUT_PATH)

# 16. Visualisierung: Aggregierte SHAP-Werte sortiert darstellen
features_sorted = sorted(aggregated_shap.items(), key=lambda x: x[1])
feature_names = [item[0] for item in features_sorted]
shap_scores = [item[1] for item in features_sorted]

plt.figure(figsize=(10, 6))
plt.barh(feature_names, shap_scores)
plt.xlabel("Aggregierter Mean(|SHAP|)")
plt.title("Aggregierter Einfluss pro Originalfeature")
plt.tight_layout()
plt.show()
