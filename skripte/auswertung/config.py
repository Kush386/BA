# Pfad zu den Immobilien Rohdaten
IN_IMMO_PATH = "data/bereinigte_daten/immobilien/alle_immo_angereichert.csv"

# Wurzelverzeichnis, in dem nach Antworten-Dateien gesucht wird
RESULTS_ROOT = "data/immobilienschätzungen"

# Prefix für die zu lesenden Dateien und für die Ausgabedateien
FILE_PREFIX = "responses_"
METRIC_PREFIX = "metrik_"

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