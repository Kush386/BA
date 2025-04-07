import pandas as pd
import json
import xgboost as xgb
import matplotlib.pyplot as plt
import config
import shap
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV

# 1. Daten einlesen (mit expliziter Encoding-Angabe)
data = pd.read_csv(config.CSV_PATH, encoding=config.CSV_ENCODING)
with open(config.JSON_PATH, 'r', encoding=config.JSON_ENCODING) as f:
    meta = json.load(f)

# 2. Auswahl der erklärenden Variablen aus den angegebenen Kategorien
feature_list = []
for category in config.FEATURE_CATEGORIES:
    feature_list.extend([var for var in meta[category].keys() if var not in config.EXCLUDE_FEATURES])
print("Verwendete Feature-Spalten:", feature_list)

# 3. Splitte die Daten in Training und Test anhand der Spalte 'split_1000'
train_data = data[data["split_1000"] == "train"]
test_data = data[data["split_1000"] == "test"]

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

# 7. Hyperparameter-Optimierung mittels GridSearchCV
param_grid = {
    'max_depth': [5, 7],
    'learning_rate': [0.1, 0.15],
    'n_estimators': [250, 275],
    'reg_lambda': [2, 2.5]
}

grid_search = GridSearchCV(
    estimator=xgb.XGBRegressor(),
    param_grid=param_grid,
    cv=5,
    scoring='neg_mean_squared_error',
    verbose=1,
    n_jobs=-1
)

grid_search.fit(X_train, y_train)
print("Beste Hyperparameter:", grid_search.best_params_)
print("Bester CV-Score (neg MSE):", grid_search.best_score_)

# 8. Finales Training des Modells auf dem gesamten Trainingsset mit den optimierten Hyperparametern
model = grid_search.best_estimator_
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

# 11. SHAP-Werte berechnen (auf den Trainingsdaten)
explainer = shap.TreeExplainer(model)
shap_values = explainer.shap_values(X_train)

# 12. Berechne den durchschnittlichen absoluten SHAP-Wert für jede Spalte
mean_abs_shap = np.abs(shap_values).mean(axis=0)
dummy_shap_dict = dict(zip(X_train.columns, mean_abs_shap))

# 13. Aggregiere die SHAP-Werte:
#     - Für numerische Features wird der jeweilige SHAP-Wert übernommen.
#     - Für kategoriale Features (in 'categorical_cols') werden die zugehörigen Dummy-Spalten aufsummiert.
aggregated_shap = {}
for feature in feature_list:
    if feature in categorical_cols:
        # Finde alle Dummy-Spalten, die von dieser kategorialen Variable abstammen
        relevant_dummies = [col for col in X_train.columns if col.startswith(feature + '_')]
        if relevant_dummies:
            aggregated_shap[feature] = sum(dummy_shap_dict[col] for col in relevant_dummies)
        else:
            if feature in dummy_shap_dict:
                aggregated_shap[feature] = dummy_shap_dict[feature]
    else:
        if feature in dummy_shap_dict:
            aggregated_shap[feature] = dummy_shap_dict[feature]

# 13b. Erstelle eine neue Meta-Struktur mit den verwendeten Variablen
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

# 14. Visualisierung: Aggregierte SHAP-Werte sortiert darstellen
features_sorted = sorted(aggregated_shap.items(), key=lambda x: x[1])
feature_names = [item[0] for item in features_sorted]
shap_scores = [item[1] for item in features_sorted]

plt.figure(figsize=(10, 6))
plt.barh(feature_names, shap_scores)
plt.xlabel("Aggregierter Mean(|SHAP|)")
plt.title("Aggregierter Einfluss pro Originalfeature")
plt.tight_layout()
plt.show()
