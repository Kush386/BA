import pandas as pd
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import config

# Einlesen der CSV-Dateien
df_results = pd.read_csv(config.IN_RESULT_PATH)
df_immo = pd.read_csv(config.IN_IMMO_PATH)

# Auswahl der relevanten Spalten aus df_immo
df_immo_subset = df_immo[['surrogate_id', 'preis']]

# Zusammenführen der DataFrames anhand der Spalte "surrogate_id"
df_joined = pd.merge(df_results, df_immo_subset, on='surrogate_id', how='left')

# Auswahl der Vorhersage-Spalten: Alle Spalten außer "surrogate_id"
prediction_columns = [col for col in df_results.columns if col != 'surrogate_id']

# Nur Zeilen beibehalten, in denen in den Vorhersage-Spalten und in "preis" Zahlen enthalten sind:
cols_to_check = prediction_columns + ['preis']
df_joined[cols_to_check] = df_joined[cols_to_check].apply(pd.to_numeric, errors='coerce')
df_joined = df_joined.dropna(subset=cols_to_check)

# Ausgabe der Anzahl der Zeilen, die in die Berechnung einfließen:
print("Anzahl der verwendeten Zeilen:", df_joined.shape[0])

# Initialisierung einer leeren Liste, um die Metriken pro Vorhersage-Spalte zu speichern
metrics_data = []

# Iteration über alle Vorhersage-Spalten und Berechnung der Metriken
for col in prediction_columns:
    errors = df_joined[col] - df_joined['preis']
    r2 = r2_score(df_joined['preis'], df_joined[col])
    mae = mean_absolute_error(df_joined['preis'], df_joined[col])
    mse = mean_squared_error(df_joined['preis'], df_joined[col])
    mape = np.mean(np.abs(errors / df_joined['preis'])) * 100  # in Prozent
    std_error = np.std(errors)
    
    metrics_data.append({
        'Prompt': col,
        'R2': r2,
        'MAE': mae,
        'MSE': mse,
        'MAPE (%)': mape,
        'Std_Error': std_error
    })

# Erstellen eines DataFrames aus den Metriken
df_metrics = pd.DataFrame(metrics_data)

# Speichern des Metrik-DataFrames als CSV
df_metrics.to_csv(config.OUT_METRIK_PFAD, index=False)

# Ausgabe der Metriken
print(df_metrics)
