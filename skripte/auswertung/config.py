# config.py

# Experiment angeben, das ausgewertet werden soll
EXPERIMENT = "xgboost"

# Pfad zu den Immobilien Rohdaten
IN_IMMO_PATH = "data/bereinigte_daten/immobilien/alle_immo_angereichert.csv"

# Pfade für spezifische Experimente
if EXPERIMENT == "xgboost":
    IN_RESULT_PATH = "data/immobilienschätzungen/xgboost/run_1000.csv"
    OUT_METRIK_PFAD = "data/immobilienschätzungen/xgboost/metrik_abc.csv"
elif EXPERIMENT == "experiment_b":
    IN_RESULT_PATH = "data/immobilienschätzungen/xgboost/responses_abc_01-mini_falscher_run.csv"
    OUT_METRIK_PFAD = "data/immobilienschätzungen/xgboost/metrik_4o-mini.csv"
else:
    raise ValueError(f"Unbekanntes Experiment: {EXPERIMENT}")
