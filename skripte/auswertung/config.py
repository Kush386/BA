import os
import glob

# Pfad zu den Immobilien Rohdaten
IN_IMMO_PATH = "data/bereinigte_daten/immobilien/alle_immo_angereichert.csv"

# Wurzelverzeichnis, in dem nach Dateien gesucht wird
RESULTS_ROOT = "data/immobilienschätzungen/regression"
# Prefixe für Dateien, die beim Einlesen ausgeschlossen werden sollen
EXCLUDE_PREFIXES = ['listen_antworten']

# Prefix für die Ausgabedateien
METRIC_PREFIX = "metrik_"
METRIC_PREFIX_LISTEN = "aggr_"

# Wurzelverzeichnis, in dem Plots und Metriken abgelegt werden sollen
RESULTS_OUTPUT_ROOT = "resultate"

# Ordner für Meta-Model-Ausgaben
META_MODEL_OUTPUT = "resultate/meta_model"

# Kategorien, nach denen differenziert ausgewertet werden soll
CATEGORY_COLUMNS = ['kanton', 'typologie_9', 'zimmergruppe']

# Standard-Metrik (MAPE, MAE, MSE, R2)
DEFAULT_METRIC = 'MAPE'

# Pfad zur Kantons‑Shapefile (für Choroplethen‑Map)
CANTON_SHAPEFILE = "data/meta_daten/shapefiles/swissBOUNDARIES3D_1_5_TLM_KANTONSGEBIET.shp"

# Pfad zur CSV-Datei mit Klassifikationen
KLASSIFIKATION_PATH = "data/immobilienschätzungen/llm/gpt-4o-mini/klassifikation/abc_variationen_klassifikation.csv"

# Pfad zur Datei mit Embedding-Ergebnissen (inkl. Preis)
EMBEDDING_PATH = "data/immobilienschätzungen/llm/gpt-4o-mini/embedding_abc_5.csv"

# Pfad zum Abspeichern der Ergebissen für einzelne 40-mini runs
ERGEBNIS_PFAD = "resultate/llm/gpt-4o-mini"

# Pfad LAMPO Antworten
LAMPO_PATH = "data/immobilienschätzungen/lampo/abc_variationen_lampo_ohne_preis_a.csv"

# Top 3 Modelle
BASE_DIR = os.path.join("data", "immobilienschätzungen", "regression")

TARGET_FILES = {
    "xgboost": "xgboost_48k_split_5000.csv",
    "faiss": "faiss_48k_split_5000.csv",
    "gpt_4o_mini": "aggr_listen_antworten_lagemass_few_shot_16_48k_split_5000.csv"
}

def find_file_paths(base_dir, targets):
    found_paths = {}
    for model, filename in targets.items():
        pattern = os.path.join(base_dir, "**", filename)
        matches = glob.glob(pattern, recursive=True)
        if matches:
            found_paths[model] = matches[0]
        else:
            found_paths[model] = None
    return found_paths

FILE_PATHS = find_file_paths(BASE_DIR, TARGET_FILES)

# Attribute die nach SHAP modelliert wurden
JSON_SHAP = "data/meta_daten/abc_einteilung_shap.json"
